# import the main window object (mw) from aqt
from aqt import mw
# import the "show info" tool from utils.py
from aqt.utils import showInfo, qconnect
# import all of the Qt GUI library
from aqt.qt import *

# fetch / update the picture field for cards currently lacking a picture
def updateNovelCovers() -> None:
    # get all cards that have an empty picture field
    card_ids = mw.col.find_cards("Picture:")

    # DEBUGGING: show count
    showInfo(f"Cards without a picture: {len(card_ids)}")

    # for each card
    for cid in card_ids:
        card = mw.col.get_card(cid)
        note = card.note()

    # filter out cards without miscinfo field

    # for each card without a picture, with miscinfo - check collection for matching miscinfo and where a picture already exists

# create a new menu item
action = QAction("Update novel covers", mw)
# set it to call testFunction when it's clicked
qconnect(action.triggered, updateNovelCovers)
# and add it to the tools menu
mw.form.menuTools.addAction(action)