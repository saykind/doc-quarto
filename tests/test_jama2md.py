from doc_quarto.jama2md import mathml


def wiris(source: str) -> str:
    """source as Jama stores it: a Wiris <img> with its MathML escaped."""
    escaped = source.translate(str.maketrans({"<": "«", ">": "»", '"': "¨", "&": "§"}))
    return f'<img class="Wirisformula" data-mathml="{escaped}" />'


MATH = '<math xmlns="http://www.w3.org/1998/Math/MathML">{}</math>'


def test_a_run_of_letters_is_a_word():
    out = mathml(wiris(MATH.format("<msub><mi>N</mi><mrow><mi>R</mi><mi>S</mi></mrow></msub>")))
    assert "<mtext>RS</mtext>" in out
    assert "<mi>N</mi>" in out


def test_a_subscript_is_not_merged_into_its_base():
    out = mathml(wiris(MATH.format("<msub><mi>P</mi><mi>i</mi></msub>")))
    assert "<mi>P</mi><mi>i</mi>" in out
    assert "mtext" not in out


def test_entities_are_read_and_spacing_dropped():
    source = MATH.format("<mi>&#952;</mi><mo>&#160;</mo><mo>&lt;</mo><mn>1</mn>")
    out = mathml(wiris(source))
    assert "θ" in out and "&lt;" in out and "160" not in out


def test_an_entity_declaration_is_left_unexpanded():
    bomb = '<!DOCTYPE m [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]>' + MATH.format("<mi>&b;</mi>")
    out = mathml(wiris(bomb))
    assert "<!ENTITY" in out
