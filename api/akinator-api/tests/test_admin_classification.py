import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi import HTTPException


API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))

from akinator_api.repositories.animal_repository import AnimalRepository
from akinator_api.routers import admin, classification
from akinator_api.schemas.admin import (
    AdminAnimalCharacteristicIn,
    AdminAnimalIn,
    AdminQuestionIn,
)
from akinator_api.schemas.classification import (
    ClassificacaoAnswerRequest,
    ClassificacaoStartRequest,
)
from akinator_api.services.sessions import GameSessionStore


ZOO_COLUMNS = [
    "animal_name", "hair", "feathers", "eggs", "milk", "airborne", "aquatic",
    "predator", "toothed", "backbone", "breathes", "venomous", "fins", "legs",
    "tail", "domestic", "catsize", "class_type",
]
SAMPLE_ZOO = pd.DataFrame(
    [["bear", 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 0, 0, 4, 1, 0, 1, 1]],
    columns=ZOO_COLUMNS,
)


class AdminAndClassificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self.temporary_directory.name) / "api-tests.sqlite3"
        with patch("pandas.read_csv", return_value=SAMPLE_ZOO):
            self.repository = AnimalRepository(database_path)
        self.sessions = GameSessionStore()

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_admin_question_crud_rejects_normalized_duplicates(self):
        created = admin.admin_criar_caracteristica(
            AdminQuestionIn(pergunta="  O animal tem listras?  "),
            self.repository,
            _email="admin@example.test",
        )
        self.assertEqual(created["pergunta"], "O animal tem listras?")

        with self.assertRaises(HTTPException) as duplicate:
            admin.admin_criar_caracteristica(
                AdminQuestionIn(pergunta="O animal tem listras?"),
                self.repository,
                _email="admin@example.test",
            )
        self.assertEqual(duplicate.exception.status_code, 409)

        updated = admin.admin_atualizar_caracteristica(
            created["id"],
            AdminQuestionIn(pergunta="O animal tem manchas?"),
            self.repository,
            _email="admin@example.test",
        )
        self.assertEqual(updated["pergunta"], "O animal tem manchas?")

        deleted = admin.admin_remover_caracteristica(
            created["id"],
            self.repository,
            _email="admin@example.test",
        )
        self.assertIn("Pergunta excluída", deleted["message"])

    def test_admin_animal_crud_persists_characteristics_and_rejects_duplicates(self):
        question = admin.admin_criar_caracteristica(
            AdminQuestionIn(pergunta="O animal tem listras?"),
            self.repository,
            _email="admin@example.test",
        )
        payload = AdminAnimalIn(
            nome="Tigre",
            caracteristicas=[
                AdminAnimalCharacteristicIn(
                    caracteristica_id=question["id"],
                    resposta=True,
                )
            ],
        )
        created = admin.admin_criar_animal(
            payload,
            self.repository,
            _email="admin@example.test",
        )
        self.assertEqual(created["caracteristicas"], [
            {"caracteristica_id": question["id"], "resposta": True}
        ])

        with self.assertRaises(HTTPException) as duplicate:
            admin.admin_criar_animal(
                AdminAnimalIn(nome="  tigre "),
                self.repository,
                _email="admin@example.test",
            )
        self.assertEqual(duplicate.exception.status_code, 409)

        updated = admin.admin_atualizar_animal(
            created["id"],
            AdminAnimalIn(nome="Tigre-siberiano"),
            self.repository,
            _email="admin@example.test",
        )
        self.assertEqual(updated["nome"], "Tigre-siberiano")

        deleted = admin.admin_remover_animal(
            created["id"],
            self.repository,
            _email="admin@example.test",
        )
        self.assertIn("Tigre-siberiano", deleted["message"])

    def test_classification_scores_correct_answer_and_caps_rounds_to_available_animals(self):
        started = classification.classificacao_start(
            ClassificacaoStartRequest(categoria="classe", totalRodadas=5),
            self.repository,
            self.sessions,
        )
        game_id = started["gameId"]
        self.assertEqual(started["rodada"]["total"], 1)

        answer = classification.classificacao_answer(
            ClassificacaoAnswerRequest(gameId=game_id, grupoId="mamifero"),
            self.repository,
            self.sessions,
        )
        self.assertTrue(answer["correto"])
        self.assertEqual(answer["pontos"], 10)
        self.assertEqual(answer["acertos"], 1)
        self.assertTrue(answer["finalizado"])
        self.assertIsNone(answer["proximaRodada"])
        self.assertNotIn(game_id, self.sessions.classification_games)

    def test_classification_rejects_unknown_game_and_group(self):
        with self.assertRaises(HTTPException) as unknown_game:
            classification.classificacao_answer(
                ClassificacaoAnswerRequest(gameId="missing", grupoId="mamifero"),
                self.repository,
                self.sessions,
            )
        self.assertEqual(unknown_game.exception.status_code, 404)

        started = classification.classificacao_start(
            ClassificacaoStartRequest(categoria="classe", totalRodadas=1),
            self.repository,
            self.sessions,
        )
        with self.assertRaises(HTTPException) as invalid_group:
            classification.classificacao_answer(
                ClassificacaoAnswerRequest(
                    gameId=started["gameId"],
                    grupoId="not-a-group",
                ),
                self.repository,
                self.sessions,
            )
        self.assertEqual(invalid_group.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
