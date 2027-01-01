import instancia
import relationship_engine as re_engine


def test_segunda_copia_no_mesmo_computador_e_bloqueada():
    primeira = instancia.travar_neste_computador(47999)
    assert primeira is not None
    assert instancia.travar_neste_computador(47999) is None
    primeira.close()


def test_jeito_de_escrever():
    assert re_engine.normalize_text("Obgd vc") == "obrigado voce"
    assert re_engine.normalize_text("obrigadooooo") == "obrigado"
    assert re_engine.normalize_text("kkkkk") == "kkkkk"
