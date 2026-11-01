# WARP2/projects/centering_image/tests/test_references_at_full_size.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_references_at_full_size.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/image_search.py (CommonsSearch,
#              WikipediaSearch, OpenverseSearch).
#  Description:
#    A found reference is kept at the size it was published — not a 384 px
#    Commons thumbnail, not cut down to 768 px, and not dropped for being
#    over 8 MB.
#  User intention (Andrew): references at full resolution. 2026-10-09, "ok
#    lets get it done" — fix 3.9 of claude/warp2_fix_plan_2026_10_09.md
#    (check B12).
# ============================================================================
import io
import json
from unittest import mock

from PIL import Image

from image_search import CommonsSearch, OpenverseSearch, WikipediaSearch

PICTURE = 'https://upload.wikimedia.org/cat.jpg'


def _big_picture() -> bytes:
    """Intention: a 1600 x 1200 photograph whose file is over 8 MB."""
    out = io.BytesIO()
    Image.effect_noise((1600, 1200), 80).convert('RGB').save(out, 'PNG')
    raw = out.getvalue()
    return raw + b'\0' * max(0, 8_100_000 - len(raw))


def _service(api_reply):
    """Intention: the search API answers `api_reply`; the picture address answers the big picture."""
    asked = []
    picture = _big_picture()

    def reply(request, timeout=None):
        asked.append(request.full_url)
        if request.full_url == PICTURE:
            return io.BytesIO(picture)
        return io.BytesIO(json.dumps(api_reply).encode())
    return reply, asked


def _kept(search, api_reply, tmp_path):
    """Intention: what one search kept, and the addresses it asked."""
    reply, asked = _service(api_reply)
    with mock.patch('urllib.request.urlopen', side_effect=reply):
        found = search.fetch({'name': 'cat'}, tmp_path)
    kept = [f for f in found if f.get('image_path')]
    assert kept, found
    with Image.open(kept[0]['image_path']) as image:
        return image.size, asked


def test_commons_keeps_the_original(tmp_path):
    """Intention: Commons was asked for a 384 px thumbnail and that was what was kept."""
    page = {'title': 'File:Cat.jpg', 'index': 1,
            'imageinfo': [{'url': PICTURE, 'thumburl': 'https://upload.wikimedia.org/thumb/384px.jpg'}]}
    size, asked = _kept(CommonsSearch(), {'query': {'pages': {'1': page}}}, tmp_path)
    assert size == (1600, 1200) and 'iiurlwidth' not in asked[0] and PICTURE in asked


def test_wikipedia_keeps_the_original(tmp_path):
    """Intention: every source was cut to 768 px, and an original over 8 MB was dropped."""
    page = {'title': 'Cat', 'index': 1, 'original': {'source': PICTURE}}
    size, _ = _kept(WikipediaSearch(), {'query': {'pages': {'1': page}}}, tmp_path)
    assert size == (1600, 1200)


def test_openverse_keeps_the_original(tmp_path):
    """Intention: the same for Openverse."""
    size, _ = _kept(OpenverseSearch(), {'results': [{'url': PICTURE, 'title': 'cat'}]}, tmp_path)
    assert size == (1600, 1200)


def test_an_online_concept_picture_is_kept_whole(tmp_path):
    """Intention: online concept pictures were cut to 512 px, and dropped over 8 MB."""
    from warp2.ask.online_concepts import OnlineConceptSearcher
    reply, _ = _service({})
    with mock.patch('urllib.request.urlopen', side_effect=reply):
        kept = OnlineConceptSearcher().download_image(PICTURE, tmp_path)
    with Image.open(kept) as image:
        assert image.size == (1600, 1200)
