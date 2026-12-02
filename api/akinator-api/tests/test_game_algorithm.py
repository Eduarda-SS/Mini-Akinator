import importlib
import os
import sys
import tempfile
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi import HTTPException, Request, Response


API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
TEST_DATABASE_DIR = tempfile.TemporaryDirectory()
os.environ["ANIMATOR_DB_PATH"] = str(Path(TEST_DATABASE_DIR.name) / "game-tests.sqlite3")

zoo_columns = [
    "animal_name", "hair", "feathers", "eggs", "milk", "airborne", "aquatic",
    "predator", "toothed", "backbone", "breathes", "venomous", "fins", "legs",
    "tail", "domestic", "catsize", "class_type",
]
sample_zoo = pd.DataFrame(
    [["bear", 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 0, 0, 4, 1, 0, 1, 1]],
    columns=zoo_columns,
)
with patch("pandas.read_csv", return_value=sample_zoo):
    main = importlib.import_module("main")


class FakeRepository:
    def __init__(self, animals, questions):
        self.animals = animals
        self.questions = questions

    def listar_animais(self):
        return self.animals.copy()

    def listar_caracteristicas(self):
        return self.questions.copy()


class GameAlgorithmTests(unittest.TestCase):
    def test_admin_api_requires_login_and_revokes_session_on_logout(self):
        credentials = {
            "ADMIN_EMAIL": "admin@example.test",
            "ADMIN_PASSWORD": "secure-test-password",
            "ADMIN_COOKIE_SECURE": "false",
        }

        def make_request(cookie=None, origin=None):
            headers = []
            if cookie:
                headers.append((b"cookie", cookie.encode("latin-1")))
            if origin:
                headers.append((b"origin", origin.encode("latin-1")))
            return Request({
                "type": "http",
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": "/api/admin",
                "raw_path": b"/api/admin",
                "query_string": b"",
                "headers": headers,
                "server": ("testserver", 80),
                "client": ("testclient", 50000),
                "app": main.app,
            })

        with patch.dict(os.environ, credentials):
            with self.assertRaises(HTTPException) as bad_origin:
                main.require_admin(make_request(origin="https://attacker.example"))
            self.assertEqual(bad_origin.exception.status_code, 403)

            with self.assertRaises(HTTPException) as unauthenticated:
                main.require_admin(make_request())
            self.assertEqual(unauthenticated.exception.status_code, 401)

            with self.assertRaises(HTTPException) as wrong_password:
                main.admin_login(
                    main.AdminLoginRequest(email="admin@example.test", senha="wrong-password"),
                    make_request(),
                    Response(),
                )
            self.assertEqual(wrong_password.exception.status_code, 401)

            login_response = Response()
            main.admin_login(
                main.AdminLoginRequest(email="admin@example.test", senha="secure-test-password"),
                make_request(),
                login_response,
            )
            self.assertIn("httponly", login_response.headers["set-cookie"].lower())
            cookie = SimpleCookie()
            cookie.load(login_response.headers["set-cookie"])
            token = cookie["animator_admin_session"].value
            authenticated_request = make_request(f"animator_admin_session={token}")
            self.assertEqual(main.require_admin(authenticated_request), "admin@example.test")

            logout_response = Response()
            main.admin_logout(authenticated_request, logout_response)
            with self.assertRaises(HTTPException) as revoked:
                main.require_admin(authenticated_request)
            self.assertEqual(revoked.exception.status_code, 401)

        animal_route = next(
            route for route in main.admin_router.routes
            if getattr(route, "path", None) == "/api/admin/animais"
            and "GET" in getattr(route, "methods", set())
        )
        self.assertIn(
            main.require_admin,
            [dependency.call for dependency in animal_route.dependant.dependencies],
        )
        api_paths = main.app.openapi()["paths"]
        self.assertIn("/api/start", api_paths)
        self.assertIn("/api/classificacao/start", api_paths)
        self.assertIn("/api/admin/animais", api_paths)

    def test_animals_and_questions_survive_repository_restart(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "persistence-test.sqlite3"
            with patch.object(main.pd, "read_csv", return_value=sample_zoo):
                repository = main.AnimalRepository(database_path)

            question = repository.criar_caracteristica_administrativa("O animal vive em grupo?")
            animal = repository.criar_animal("Tigre", {question.atributo: True})
            repository.atualizar_caracteristica(question.id, "O animal costuma viver em grupo?")
            repository.atualizar_animal(animal.id, "Tigre-siberiano", {question.atributo: False})

            with patch.object(main.pd, "read_csv", side_effect=AssertionError("dataset should not reload")):
                restored = main.AnimalRepository(database_path)

            restored_question = next(
                item for item in restored.listar_caracteristicas() if item.id == question.id
            )
            restored_animal = next(
                item for item in restored.listar_animais() if item.id == animal.id
            )
            self.assertEqual(restored_question.pergunta, "O animal costuma viver em grupo?")
            self.assertEqual(restored_animal.nome, "Tigre-siberiano")
            self.assertFalse(restored_animal.caracteristicas[question.atributo])

    def test_learning_endpoint_persists_the_learned_animal_and_question(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "learn-test.sqlite3"
            with patch.object(main.pd, "read_csv", return_value=sample_zoo):
                repository = main.AnimalRepository(database_path)

            game_id = "learn-persistence-test"
            main.jogos[game_id] = main.Jogo(game_id, repository)
            payload = main.LearnRequest(
                gameId=game_id,
                animalName="Tigre",
                differentiatingQuestionText="O animal tem listras?",
                differentiatingQuestionAnswerForNewAnimal="yes",
            )
            try:
                response = main.learn_new_animal(payload)
            finally:
                main.jogos.pop(game_id, None)

            with patch.object(main.pd, "read_csv", side_effect=AssertionError("dataset should not reload")):
                restored = main.AnimalRepository(database_path)

            animal = next(item for item in restored.listar_animais() if item.nome == "Tigre")
            question = restored.buscar_caracteristica_por_pergunta("O animal tem listras?")
            self.assertEqual(response["animal"]["nome"], "Tigre")
            self.assertIsNotNone(question)
            self.assertTrue(animal.caracteristicas[question.atributo])

    def test_seeded_question_bank_covers_the_new_trait_groups(self):
        questions = main.AnimalRepository.PERGUNTAS
        attributes = {question["atributo"] for question in questions}
        texts = {question["pergunta"] for question in questions}

        self.assertGreaterEqual(len(questions), 59)
        self.assertEqual(len(attributes), len(questions))
        self.assertIn("O animal usa ferramentas (pedras, galhos, etc.) para obter comida?", texts)
        self.assertIn("O animal consegue detectar campos elétricos ou magnéticos?", texts)
        self.assertIn("O animal passa por metamorfose completa durante o desenvolvimento?", texts)

    def test_tree_skips_attributes_redundant_for_remaining_candidates(self):
        questions = [
            main.Caracteristica(1, "mammal", "É mamífero?"),
            main.Caracteristica(2, "cold_blooded", "Tem sangue frio?"),
            main.Caracteristica(3, "nocturnal", "É noturno?"),
        ]
        animals = [
            main.Animal(1, "A", {"mammal": True, "cold_blooded": False, "nocturnal": True}),
            main.Animal(2, "B", {"mammal": True, "cold_blooded": False, "nocturnal": False}),
            main.Animal(3, "C", {"mammal": False, "cold_blooded": True, "nocturnal": False}),
        ]
        game = main.Jogo("test", FakeRepository(animals, questions))
        game.iniciar()
        game.registrar_resposta(questions[0], "yes")

        next_question = game.proxima_pergunta()

        self.assertEqual(next_question.atributo, "nocturnal")
        self.assertEqual({animal.nome for animal in game.candidatos}, {"A", "B"})

    def test_partially_known_question_is_used_after_full_splits_and_round_can_end_early(self):
        separating = main.Caracteristica(1, "group", "Vive em grupo?")
        partially_known = main.Caracteristica(2, "stripes", "Ele tem listras?")
        animals = [
            main.Animal(1, "Tigre", {"group": True, "stripes": True}),
            main.Animal(2, "Animal desconhecido", {"group": True}),
            main.Animal(3, "Outro A", {"group": False}),
            main.Animal(4, "Outro B", {"group": False}),
        ]
        game = main.Jogo("partial-question-test", FakeRepository(animals, [separating, partially_known]))
        first_question = game.iniciar()
        self.assertEqual(first_question.id, separating.id)

        game.registrar_resposta(first_question, "yes")
        next_step = main.avancar_jogo(game)

        self.assertEqual(next_step.status, "playing")
        self.assertEqual(next_step.question.id, partially_known.id)
        game.registrar_resposta(partially_known, "yes")

        final_step = main.avancar_jogo(game)

        self.assertEqual(final_step.status, "guessing")
        self.assertEqual(len(game.perguntas_rodada_ids), 2)

    def test_question_randomization_includes_near_best_splits(self):
        questions = [
            main.Caracteristica(1, "balanced", "Divisão balanceada?"),
            main.Caracteristica(2, "near_best", "Divisão quase tão boa?"),
            main.Caracteristica(3, "weak", "Divisão fraca?"),
        ]
        animals = [
            main.Animal(1, "A", {"balanced": True, "near_best": True, "weak": True}),
            main.Animal(2, "B", {"balanced": True, "near_best": True, "weak": False}),
            main.Animal(3, "C", {"balanced": True, "near_best": True, "weak": False}),
            main.Animal(4, "D", {"balanced": False, "near_best": True, "weak": False}),
            main.Animal(5, "E", {"balanced": False, "near_best": False, "weak": False}),
            main.Animal(6, "F", {"balanced": False, "near_best": False, "weak": False}),
        ]
        game = main.Jogo("test", FakeRepository(animals, questions))
        game.candidatos = animals
        game.perguntas_ordenadas = questions

        with patch("main.random.choices", side_effect=lambda population, weights, k: [population[-1]]) as chooser:
            question = game.proxima_pergunta()

        self.assertEqual(question.atributo, "near_best")
        self.assertEqual(
            [item.atributo for item in chooser.call_args.args[0]],
            ["balanced", "near_best"],
        )

    def test_guess_randomizes_among_equally_compatible_animals(self):
        animals = [
            main.Animal(1, "A", {"trait": True}),
            main.Animal(2, "B", {"trait": True}),
        ]
        question = main.Caracteristica(1, "trait", "Tem essa característica?")
        game = main.Jogo("test", FakeRepository(animals, [question]))
        game.candidatos = animals

        with patch("main.random.choice", return_value=animals[1]):
            guess = game.tentar_adivinhar()

        self.assertIs(guess, animals[1])

    def test_fallback_guess_randomizes_among_near_best_matches(self):
        questions = [
            main.Caracteristica(index, f"trait_{index}", f"Pergunta {index}?")
            for index in range(1, 11)
        ]
        best_match = main.Animal(1, "Melhor", {question.atributo: True for question in questions})
        near_match = main.Animal(2, "Quase melhor", {
            question.atributo: index < 10
            for index, question in enumerate(questions, start=1)
        })
        weak_match = main.Animal(3, "Pior", {
            question.atributo: index <= 5
            for index, question in enumerate(questions, start=1)
        })
        game = main.Jogo("test", FakeRepository([best_match, near_match, weak_match], questions))
        for question in questions:
            game.caminho.registrar(question, "yes")

        with patch("main.random.choices", side_effect=lambda population, weights, k: [population[-1]]) as chooser:
            guess = game.tentar_adivinhar()

        self.assertIs(guess, near_match)
        self.assertEqual([animal.nome for animal in chooser.call_args.args[0]], ["Melhor", "Quase melhor"])

    def test_unknown_traits_do_not_eliminate_candidates(self):
        question = main.Caracteristica(1, "trait", "Tem essa característica?")
        animals = [
            main.Animal(1, "Sim", {"trait": True}),
            main.Animal(2, "Não", {"trait": False}),
            main.Animal(3, "Desconhecido", {}),
        ]
        game = main.Jogo("test", FakeRepository(animals, [question]))
        game.iniciar()

        game.registrar_resposta(question, "yes")

        self.assertEqual({animal.nome for animal in game.candidatos}, {"Sim", "Desconhecido"})

    def test_changing_an_answer_discards_the_later_branch(self):
        first = main.Caracteristica(1, "first", "Primeira?")
        second = main.Caracteristica(2, "second", "Segunda?")
        path = main.Caminho()
        path.registrar(first, "yes")
        path.registrar(second, "no")

        path.registrar(first, "no")

        self.assertEqual(path.perguntas_feitas_ids(), [first.id])

    def test_unchanged_review_continues_the_existing_branch(self):
        first = main.Caracteristica(1, "first", "Primeira?")
        second = main.Caracteristica(2, "second", "Segunda?")
        animals = [main.Animal(1, "A", {"first": True, "second": True})]
        game = main.Jogo("test", FakeRepository(animals, [first, second]))
        game.perguntas_ordenadas = [first, second]
        game.caminho.registrar(first, "yes")
        game.caminho.registrar(second, "no")

        next_question = game.proxima_pergunta_respondida_apos(first.id)

        self.assertEqual(next_question.id, second.id)

    def test_round_asks_up_to_fifteen_distinct_useful_questions(self):
        questions = [
            main.Caracteristica(index, f"trait_{index}", f"Pergunta {index}?")
            for index in range(1, 16)
        ]
        animals = [
            main.Animal(1, "A", {question.atributo: True for question in questions}),
            main.Animal(2, "B", {question.atributo: False for question in questions}),
            main.Animal(3, "C", {
                question.atributo: index % 2 == 0
                for index, question in enumerate(questions)
            }),
        ]
        game = main.Jogo("test", FakeRepository(animals, questions))
        game.iniciar()

        for index in range(15):
            question = game.proxima_pergunta()
            self.assertIsNotNone(question)
            game.registrar_resposta(question, "dont_know")
            result = main.avancar_jogo(game)
            self.assertEqual(result.status, "guessing" if index == 14 else "playing")

    def test_rejected_guess_starts_a_new_round_from_remaining_animals(self):
        first = main.Caracteristica(1, "first", "Primeira?")
        next_question = main.Caracteristica(2, "second", "Segunda?")
        animals = [
            main.Animal(1, "Palpite errado", {"first": True, "second": True}),
            main.Animal(2, "Alternativa A", {"first": False, "second": True}),
            main.Animal(3, "Alternativa B", {"first": False, "second": False}),
        ]
        game = main.Jogo("test", FakeRepository(animals, [first, next_question]))
        game.perguntas_ordenadas = [first, next_question]
        game.candidatos = [animals[0]]
        game.caminho.registrar(first, "yes")
        game.perguntas_rodada_ids = [first.id]
        game.ultimo_palpite = animals[0]
        game.tentativas = 1

        game.descartar_palpite_atual()
        result = main.avancar_jogo(game)

        self.assertEqual(result.status, "playing")
        self.assertEqual(result.question.id, next_question.id)
        self.assertEqual(game.perguntas_rodada_ids, [])

    def test_tenth_rejected_guess_reaches_the_attempt_limit(self):
        first = main.Caracteristica(1, "first", "Primeira?")
        next_question = main.Caracteristica(2, "second", "Segunda?")
        animals = [
            main.Animal(1, "Palpite", {"first": True, "second": True}),
            main.Animal(2, "Alternativa A", {"first": False, "second": True}),
            main.Animal(3, "Alternativa B", {"first": False, "second": False}),
        ]
        game_id = "attempt-limit-test"
        game = main.Jogo(game_id, FakeRepository(animals, [first, next_question]))
        game.perguntas_ordenadas = [first, next_question]
        game.candidatos = [animals[0]]
        game.caminho.registrar(first, "yes")
        game.perguntas_rodada_ids = [first.id]
        game.ultimo_palpite = animals[0]
        game.melhor_palpite_historico = animals[0]
        game.tentativas = 9
        main.jogos[game_id] = game
        payload = main.GuessFeedbackRequest(gameId=game_id, accepted=False)

        try:
            response = main.guess_feedback(payload)
            self.assertEqual(response.status, "playing")
            self.assertEqual(response.question.id, next_question.id)

            game.tentativas = 10
            response = main.guess_feedback(payload)
            self.assertEqual(response.status, "limit_reached")
        finally:
            main.jogos.pop(game_id, None)


if __name__ == "__main__":
    unittest.main()
