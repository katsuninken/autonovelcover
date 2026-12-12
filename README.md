# Auto Novel Cover
An Anki addon for updating the Picture field of cards mined from Light Novels.

I find it helpful to add an image of the cover in the Picture field for LNs I'm reading / mining from. Previously I was downloading the image manually, then using the [batch edit addon](https://ankiweb.net/shared/info/291119185) to add the cover image to any new cards I mined. This addon checks the "MiscInfo" field of previous cards for an existing cover image, then updates newly added cards with the same cover image.

# Setup
Tested with the [Kiku note type](https://github.com/youyoumu/kiku). Uses the Anki note fields "Picture" for the cover image and "MiscInfo" for the LN's title. For use with [ttsu reader](https://reader.ttsu.app/manage) and [Yomitan](https://yomitan.wiki/). In Yomitan set MiscInfo to `{document-title}`, see [Kiku Yomitan setup](https://kiku.youyoumu.my.id/installation.html).

# Usage
In Anki, click Tools -> Update Novel Covers

# Todo
- Automatic searching / downloading covers for new LNs.
- Confirmation popup