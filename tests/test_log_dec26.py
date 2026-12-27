"""Dec 26 log: gpt-oss sent null for show_diagram's unused fields and Groq refused the call."""
import skills


def test_show_diagram_fields_take_null():
    spec = next(s for s in skills.SKILLS if s["name"] == "show_diagram")
    props = spec["parameters"]["properties"]
    for k in ("topic", "change", "source"):
        assert "null" in props[k]["type"], k
