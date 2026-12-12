import functools
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable

import requests

# import the main window object (mw) from aqt
from aqt import mw

# import QueryOp to run network work off the UI thread
from aqt.operations import QueryOp

# import all of the Qt GUI library
from aqt.qt import *

# import the "show info" tool from utils.py
from aqt.utils import qconnect, showInfo


# build a dictionary of miscinfo -> picture from the entire collection
def buildDictionary() -> dict[str, str]:
    # init empty dict
    picturesByMiscInfo: dict[str, str] = {}

    noteIds = mw.col.find_notes("Picture:_* MiscInfo:_*")

    # for all notes in collection with a picture and miscinfo
    # TODO: chooses last valid entry for a given miscinfo - assert that all the pictures are the same (might cause issues with non novel cards)
    for noteId in noteIds:
        note = mw.col.get_note(noteId)
        miscInfo = note["MiscInfo"]
        picture = note["Picture"]

        picturesByMiscInfo[miscInfo] = picture

    return picturesByMiscInfo


# copy pictures that already exist in the collection onto notes missing one
def fillFromLocalPictures() -> int:
    # build the dictionary
    picturesByMiscInfo = buildDictionary()

    # notes with an empty "Picture" field AND a non-empty "miscinfo" field
    noteIds = mw.col.find_notes("Picture: MiscInfo:_*")

    # count how many notes get updated
    updatedCount = 0

    # for each notes without a picture and with miscinfo
    for noteId in noteIds:
        note = mw.col.get_note(noteId)
        miscInfo = note["MiscInfo"]

        # if the miscinfo matches an entry in the dictionary
        if miscInfo in picturesByMiscInfo:
            picture = picturesByMiscInfo[miscInfo]
            # update (replace) the note's picture field
            note["Picture"] = picture
            mw.col.update_note(note)
            updatedCount += 1

    return updatedCount


# network headers for the cover search
HEADERS = {"User-Agent": "autonovelcover/0.1 (Anki addon)"}

# Google Books endpoints (the legacy volume feed works without an API key)
BOOKS_FEED_URL = "https://books.google.com/books/feeds/volumes"
BOOKS_PREVIEW_URL = "https://books.google.com/books/content"
BOOKS_COVER_URL = "https://books.google.com/books/publisher/content/images/frontcover"

ATOM = {"atom": "http://www.w3.org/2005/Atom", "dc": "http://purl.org/dc/terms"}
THUMBNAIL_REL = "http://schemas.google.com/books/2008/thumbnail"


# small preview of a cover, shown in the picker
def previewUrl(volumeId: str) -> str:
    return f"{BOOKS_PREVIEW_URL}?id={volumeId}&printsec=frontcover&img=1&zoom=5"


# full-size cover written to the media folder (~800px wide)
def coverUrl(volumeId: str) -> str:
    return f"{BOOKS_COVER_URL}/{volumeId}?fife=w800"


# fetch one image, raising on HTTP errors
def fetchImage(url: str, timeout: int = 20) -> bytes:
    response = requests.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.content


# search Google Books for candidate covers; returns (label, volume id, thumbnail) tuples
def searchCovers(query: str) -> list[tuple[str, str, bytes | None]]:
    response = requests.get(
        BOOKS_FEED_URL,
        params={"q": query, "max-results": 10},
        headers=HEADERS,
        timeout=20,
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)

    results: list[tuple[str, str, bytes | None]] = []
    seenIds: set[str] = set()
    for entry in root.findall("atom:entry", ATOM):
        # the volume id is embedded in the thumbnail link
        volumeId = None
        for link in entry.findall("atom:link", ATOM):
            if link.get("rel") == THUMBNAIL_REL:
                match = re.search(r"[?&]id=([^&]+)", link.get("href", ""))
                if match:
                    volumeId = match.group(1)
                break
        if not volumeId or volumeId in seenIds:
            continue
        seenIds.add(volumeId)

        title = entry.findtext("dc:title", default="unknown title", namespaces=ATOM)
        author = entry.findtext("dc:creator", default="", namespaces=ATOM) or ""
        label = f"{title} - {author}" if author else title

        try:
            thumbnail = fetchImage(previewUrl(volumeId))
        except (requests.RequestException, ValueError):
            thumbnail = None
        results.append((label, volumeId, thumbnail))

    return results


# download one cover from Google Books as image bytes
def downloadCover(volumeId: str) -> bytes:
    return fetchImage(coverUrl(volumeId), timeout=30)


# dialog: confirm a fetched cover for one miscinfo, or retype the search
class CoverPicker(QDialog):
    def __init__(self, miscInfo: str, noteCount: int) -> None:
        super().__init__(mw)
        self.setWindowTitle("Fetch missing covers")
        self.resize(560, 480)

        # chosen cover id, or None if the user skipped
        self.chosenCoverId: int | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{miscInfo} - {noteCount} note(s) without a picture"))

        # editable query, pre-filled with the exact miscinfo
        self.queryEdit = QLineEdit(miscInfo)
        self.searchButton = QPushButton("Search")
        queryRow = QHBoxLayout()
        queryRow.addWidget(QLabel("Search:"))
        queryRow.addWidget(self.queryEdit)
        queryRow.addWidget(self.searchButton)
        layout.addLayout(queryRow)

        self.statusLabel = QLabel("Searching Open Library")
        layout.addWidget(self.statusLabel)

        self.resultsView = QListWidget()
        self.resultsView.setIconSize(QSize(96, 144))
        layout.addWidget(self.resultsView)

        useButton = QPushButton("Use selected cover")
        skipButton = QPushButton("Skip")
        buttonRow = QHBoxLayout()
        buttonRow.addStretch()
        buttonRow.addWidget(useButton)
        buttonRow.addWidget(skipButton)
        layout.addLayout(buttonRow)

        qconnect(self.searchButton.clicked, self.search)
        qconnect(self.queryEdit.returnPressed, self.search)
        qconnect(self.resultsView.itemDoubleClicked, self.acceptSelected)
        qconnect(useButton.clicked, self.acceptSelected)
        qconnect(skipButton.clicked, self.reject)

        # search the exact miscinfo first, once the dialog is on screen
        QTimer.singleShot(0, self.search)

    def search(self) -> None:
        query = self.queryEdit.text().strip()
        self.resultsView.clear()
        self.chosenCoverId = None
        if not query:
            self.statusLabel.setText("Type a search query first.")
            return

        # network work runs on a background thread, so Anki keeps responding
        self.statusLabel.setText("Searching Open Library")
        self.searchButton.setEnabled(False)
        (
            QueryOp(
                parent=self,
                op=lambda _col: searchCovers(query),
                success=self.showResults,
            )
            .failure(self.showSearchError)
            .without_collection()
            .with_progress("Searching Open Library")
            .run_in_background()
        )

    def showSearchError(self, error: Exception) -> None:
        self.searchButton.setEnabled(True)
        self.statusLabel.setText(f"Search failed: {error}")

    def showResults(self, results: list[tuple[str, int, bytes | None]]) -> None:
        self.searchButton.setEnabled(True)
        # the user may have skipped while the search was running
        if not self.isVisible():
            return

        if not results:
            self.statusLabel.setText("No results.")
            self.queryEdit.setFocus()
            self.queryEdit.selectAll()
            return

        self.statusLabel.setText(f"{len(results)} result(s).")
        for label, coverId, thumbnail in results:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, coverId)
            if thumbnail:
                pixmap = QPixmap()
                if pixmap.loadFromData(thumbnail):
                    item.setIcon(QIcon(pixmap))
            self.resultsView.addItem(item)

        self.resultsView.setCurrentRow(0)

    def acceptSelected(self) -> None:
        item = self.resultsView.currentItem()
        if item is None:
            self.statusLabel.setText("Pick a result first, or press Skip.")
            return
        self.chosenCoverId = item.data(Qt.ItemDataRole.UserRole)
        self.accept()


# ask the user for covers from the web for notes that still have none;
# calls onDone(updatedCount) when the wizard finishes
def fetchMissingCovers(onDone: Callable[[int], None]) -> None:
    # group the notes that still have no picture by their exact miscinfo
    noteIdsByMiscInfo: dict[str, list[int]] = {}
    for noteId in mw.col.find_notes("Picture: MiscInfo:_*"):
        note = mw.col.get_note(noteId)
        if "Picture" not in note or "MiscInfo" not in note:
            continue
        noteIdsByMiscInfo.setdefault(note["MiscInfo"], []).append(noteId)

    if not noteIdsByMiscInfo:
        onDone(0)
        return

    miscInfos = sorted(noteIdsByMiscInfo)
    updatedCount = 0
    index = 0

    def storeCover(coverData: bytes, coverId: int, noteIds: list[int]) -> None:
        nonlocal updatedCount
        # store the image in the collection's media folder and reference it
        filename = mw.col.media.write_data(f"autonovelcover_{coverId}.jpg", coverData)
        for noteId in noteIds:
            note = mw.col.get_note(noteId)
            note["Picture"] = f'<img src="{filename}">'
            mw.col.update_note(note)
            updatedCount += 1
        nextMiscInfo()

    def storeFailed(error: Exception) -> None:
        showInfo(f"Could not download the cover: {error}")
        nextMiscInfo()

    # one confirmation per miscinfo, not per note
    def nextMiscInfo() -> None:
        nonlocal index

        while index < len(miscInfos):
            miscInfo = miscInfos[index]
            index += 1
            noteIds = noteIdsByMiscInfo[miscInfo]

            picker = CoverPicker(miscInfo, len(noteIds))
            if (
                picker.exec() != QDialog.DialogCode.Accepted
                or picker.chosenCoverId is None
            ):
                continue

            # download on a background thread, then apply on the main thread
            (
                QueryOp(
                    parent=mw,
                    op=lambda _col, coverId=picker.chosenCoverId: downloadCover(
                        coverId
                    ),
                    success=functools.partial(
                        storeCover, coverId=picker.chosenCoverId, noteIds=noteIds
                    ),
                )
                .failure(storeFailed)
                .without_collection()
                .with_progress("Downloading cover")
                .run_in_background()
            )
            return

        onDone(updatedCount)

    nextMiscInfo()


# the single menu action: fill from existing pictures first, then ask for the rest
def updateNovelCovers() -> None:
    localCount = fillFromLocalPictures()

    def afterWeb(webCount: int) -> None:
        stillMissing = len(mw.col.find_notes("Picture: MiscInfo:_*"))
        message = (
            f"Updated {localCount + webCount} notes with pictures"
            f"\n{localCount} from existing pictures, {webCount} from the web"
        )
        if stillMissing:
            message += f"\n{stillMissing} note(s) still have no picture"
        showInfo(message)

    fetchMissingCovers(afterWeb)


# create a new menu item
action = QAction("Update Novel Covers", mw)
# set it to call updateNovelCovers when it's clicked
qconnect(action.triggered, updateNovelCovers)
# and add it to the tools menu
mw.form.menuTools.addAction(action)
