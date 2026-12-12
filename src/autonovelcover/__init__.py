# import the main window object (mw) from aqt
from aqt import mw
# import the "show info" tool from utils.py
from aqt.utils import showInfo, qconnect
# import all of the Qt GUI library
from aqt.qt import *

# build a dictionary of miscinfo -> picture from the entire collection
def buildDictionary() -> dict[str, str]:
    # init empty dict
    picturesByMiscInfo : dict[str, str] = {}

    noteIds = mw.col.find_notes("Picture:_* miscinfo:_*")

    # for all notes in collection with a picture and miscinfo
    for noteId in noteIds:
        note = mw.col.get_note(noteId)
        miscInfo = note["miscinfo"]
        picture = note["picture"]

        picturesByMiscInfo[miscInfo] = picture

    return picturesByMiscInfo

# fetch / update the picture field for cards currently lacking a picture
def updateNovelCovers() -> None:
    # cards with an empty "Picture" field AND a non-empty "miscinfo" field
    cardIds = mw.col.find_cards("Picture: miscinfo:_*")

    # DEBUGGING: show count of cards in collection missing a picture
    showInfo(f"Cards without a picture that have miscinfo: {len(cardIds)}")

    # for each card without a picture and with miscinfo
    for cardId in cardIds:
        card = mw.col.get_card(cid)
        note = card.note()

# create a new menu item
action = QAction("Update novel covers", mw)
# set it to call testFunction when it's clicked
qconnect(action.triggered, updateNovelCovers)
# and add it to the tools menu
mw.form.menuTools.addAction(action)
