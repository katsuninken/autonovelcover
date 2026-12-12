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

    noteIds = mw.col.find_notes("Picture:_* MiscInfo:_*")

    # for all notes in collection with a picture and miscinfo
    # TODO: chooses last valid entry for a given miscinfo - assert that all the pictures are the same (might cause issues with non novel cards)
    for noteId in noteIds:
        note = mw.col.get_note(noteId)
        miscInfo = note["MiscInfo"]
        picture = note["Picture"]

        picturesByMiscInfo[miscInfo] = picture

    return picturesByMiscInfo

# fetch / update the picture field for notes currently lacking a picture
def updateNovelCovers() -> None:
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

    # show how many notes were updated
    showInfo(f"Updated {updatedCount} notes with pictures")

# create a new menu item
action = QAction("Update novel covers", mw)
# set it to call testFunction when it's clicked
qconnect(action.triggered, updateNovelCovers)
# and add it to the tools menu
mw.form.menuTools.addAction(action)
