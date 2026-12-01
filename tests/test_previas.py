"""A mesma prévia não pode autorizar duas confirmações concorrentes."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from previas import ArmazenamentoPrevias, PreviaInvalida


class TestConsumoConcorrente(unittest.TestCase):
    def test_apenas_um_consumidor_obtem_o_conteudo_da_previa(self):
        with tempfile.TemporaryDirectory() as pasta:
            armazenamento = ArmazenamentoPrevias(Path(pasta), secrets.token_bytes(32))
            dono = secrets.token_hex(32)
            conteudo = b'conteudo de uma previa validada'
            identificador = armazenamento.guardar(conteudo, dono, 'indicadores.csv', {})
            barreira = Barrier(2)
            consulta_original = armazenamento.consultar

            def consultar_antes_da_disputa(*args):
                resultado = consulta_original(*args)
                # Ambas as solicitações verificaram a prévia antes de tentarem
                # reservá-la; a disputa acontece na operação atômica de consumo.
                barreira.wait(timeout=5)
                return resultado

            def consumir():
                try:
                    with armazenamento.consumir(identificador, dono) as recebido:
                        return 'consumida', recebido
                except PreviaInvalida:
                    return 'indisponivel', None

            with patch.object(armazenamento, 'consultar', side_effect=consultar_antes_da_disputa):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    futuros = [executor.submit(consumir) for _ in range(2)]
                    resultados = [futuro.result(timeout=10) for futuro in futuros]
            self.assertCountEqual(resultados, [('consumida', conteudo), ('indisponivel', None)])
            self.assertEqual(list(Path(pasta).iterdir()), [])
