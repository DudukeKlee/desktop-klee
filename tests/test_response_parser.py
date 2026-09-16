from src.chat.response_parser import parse_response, strip_metadata_for_streaming


def test_parse_response_extracts_and_clamps_affection():
    result = parse_response("Hello\n---+++---\n{\"affection\": 99}")

    assert result.text == "Hello"
    assert result.affection == 2


def test_parse_response_handles_missing_metadata():
    result = parse_response("A plain reply")

    assert result.text == "A plain reply"
    assert result.affection == 0
    assert result.emotion == "normal"
    assert result.action == "idle"


def test_streaming_output_hides_metadata_until_dialogue_is_complete():
    raw = "正在回复\n---+++---\n{\"affection\": -1}"

    assert strip_metadata_for_streaming(raw) == "正在回复"

