import pytest

from tattva.gateway.errors import ErrorCode, UnsupportedInputError
from tattva.gateway.url import extract_video_id, timestamp_url

ID = "i1tZN41VKcE"


@pytest.mark.parametrize(
    "url",
    [
        "https://youtu.be/i1tZN41VKcE?si=OWGYp9Lotz-r_gTp",
        "youtu.be/i1tZN41VKcE",
        "https://www.youtube.com/watch?v=i1tZN41VKcE",
        "https://www.youtube.com/watch?feature=share&v=i1tZN41VKcE&t=42s",
        "https://m.youtube.com/watch?v=i1tZN41VKcE&list=PL123",
        "https://music.youtube.com/watch?v=i1tZN41VKcE",
        "https://www.youtube.com/shorts/i1tZN41VKcE",
        "https://www.youtube.com/embed/i1tZN41VKcE?start=10",
        "https://www.youtube-nocookie.com/embed/i1tZN41VKcE",
        "https://www.youtube.com/live/i1tZN41VKcE?si=abc",
        "https://www.youtube.com/v/i1tZN41VKcE",
        "http://youtube.com/watch?v=i1tZN41VKcE",
        "  https://youtu.be/i1tZN41VKcE  ",
        "i1tZN41VKcE",
    ],
)
def test_extract_video_id_variants(url):
    assert extract_video_id(url) == ID


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not a url",
        "https://vimeo.com/123456789",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/@somechannel",
        "https://www.youtube.com/playlist?list=PL123",
        "https://youtu.be/",
        "https://evil.example.com/watch?v=i1tZN41VKcE",
    ],
)
def test_extract_video_id_rejects_invalid(url):
    with pytest.raises(UnsupportedInputError) as exc:
        extract_video_id(url)
    assert exc.value.code is ErrorCode.INVALID_URL


def test_timestamp_url_floors_seconds():
    assert timestamp_url(ID, 61.9) == f"https://www.youtube.com/watch?v={ID}&t=61s"
    assert timestamp_url(ID, -3) == f"https://www.youtube.com/watch?v={ID}&t=0s"
