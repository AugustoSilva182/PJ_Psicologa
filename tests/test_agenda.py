"""Testes das regras da agenda clínica, feriados, bloqueios e cancelamentos."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy.exc import IntegrityError

from app.models import Agendamento, Bloqueio, db
from app.services.holidays_br import calcular_pascoa, verificar_feriado_br
from app.services.schedule import obter_agenda_dia, obter_agenda_semana
from tests.base import BaseAppTestCase


class TestAgenda(BaseAppTestCase):
    """Valida disponibilidade, reserva, concorrência, feriados, bloqueios e cancelamentos."""

    def _agendar_post(self, dt: datetime, observacoes: str = ""):
        csrf_token = self.obter_csrf_token("/agenda")
        return self.client.post(
            "/agendar",
            data={
                "csrf_token": csrf_token,
                "data_hora": dt.strftime("%Y-%m-%dT%H:%M"),
                "observacoes": observacoes,
                "visao": "dia",
                "data_retorno": dt.date().isoformat(),
            },
            follow_redirects=False,
        )

    def _proxima_data_feriado(self, mes: int, dia: int) -> date:
        hoje = date.today()
        candidato = date(hoje.year, mes, dia)
        if candidato <= hoje:
            candidato = date(hoje.year + 1, mes, dia)
        return candidato

    def _proxima_sexta_santa(self) -> date:
        hoje = date.today()
        candidato = calcular_pascoa(hoje.year) - timedelta(days=2)
        if candidato <= hoje:
            candidato = calcular_pascoa(hoje.year + 1) - timedelta(days=2)
        return candidato

    def test_listagem_semanal_e_diaria_diferencia_disponivel_e_ocupado(self) -> None:
        paciente = self.criar_paciente()
        slot_ocupado = self.proximo_slot_util(hora=10)
        ag = Agendamento(
            usuario_id=paciente.id,
            data_hora=slot_ocupado,
            status="confirmado",
        )
        db.session.add(ag)
        db.session.commit()

        dia = obter_agenda_dia(slot_ocupado.date())
        slots_por_hora = {s["hora_str"]: s for s in dia["slots"]}
        self.assertEqual(slots_por_hora["10:00"]["status"], "ocupado")
        self.assertFalse(slots_por_hora["10:00"]["disponivel"])
        self.assertEqual(slots_por_hora["11:00"]["status"], "disponivel")
        self.assertTrue(slots_por_hora["11:00"]["disponivel"])

        semana = obter_agenda_semana(slot_ocupado.date())
        self.assertEqual(len(semana), 7)
        dia_na_semana = next(d for d in semana if d["data"] == slot_ocupado.date())
        slots_semana = {s["hora_str"]: s for s in dia_na_semana["slots"]}
        self.assertFalse(slots_semana["10:00"]["disponivel"])
        self.assertTrue(slots_semana["11:00"]["disponivel"])

        # Verifica também renderização HTTP das duas visões
        self.login(paciente.email)
        resp_sem = self.client.get(
            f"/agenda?visao=semana&data={slot_ocupado.date().isoformat()}"
        )
        resp_dia = self.client.get(
            f"/agenda?visao=dia&data={slot_ocupado.date().isoformat()}"
        )
        self.assertEqual(resp_sem.status_code, 200)
        self.assertEqual(resp_dia.status_code, 200)
        self.assertIn("Sua reserva", resp_dia.get_data(as_text=True))
        self.assertIn("Disponível", resp_dia.get_data(as_text=True))

    def test_criacao_agendamento_futuro_em_dia_util(self) -> None:
        paciente = self.criar_paciente()
        self.login(paciente.email)
        slot = self.proximo_slot_util(hora=14)

        resp = self._agendar_post(slot, observacoes="Primeira sessão de avaliação")
        self.assertEqual(resp.status_code, 302)

        salvo = Agendamento.query.filter_by(data_hora=slot, status="confirmado").first()
        self.assertIsNotNone(salvo)
        assert salvo is not None
        self.assertEqual(salvo.usuario_id, paciente.id)
        self.assertEqual(salvo.observacoes, "Primeira sessão de avaliação")

    def test_bloqueio_contra_duplo_agendamento_logica_e_indice_unico(self) -> None:
        paciente1 = self.criar_paciente(email="p1@exemplo.test")
        paciente2 = self.criar_paciente(email="p2@exemplo.test")
        slot = self.proximo_slot_util(hora=9)

        # Primeiro agendamento via rota
        self.login(paciente1.email)
        resp1 = self._agendar_post(slot)
        self.assertEqual(resp1.status_code, 302)
        self.logout()

        # Segundo agendamento no mesmo horário via rota é recusado pela lógica
        self.login(paciente2.email)
        resp2 = self._agendar_post(slot)
        self.assertEqual(resp2.status_code, 302)
        self.assertEqual(
            Agendamento.query.filter_by(data_hora=slot, status="confirmado").count(),
            1,
        )

        # Tentativa direta no ORM viola índice único parcial uq_agendamentos_slot_confirmado
        duplicado = Agendamento(
            usuario_id=paciente2.id,
            data_hora=slot,
            status="confirmado",
        )
        db.session.add(duplicado)
        with self.assertRaises(IntegrityError):
            db.session.commit()
        db.session.rollback()

    def test_rejeita_data_passada_horario_fora_da_grade_e_fim_de_semana(self) -> None:
        paciente = self.criar_paciente()
        self.login(paciente.email)

        # Data passada
        ontem = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) - timedelta(days=2)
        self._agendar_post(ontem)
        self.assertIsNone(Agendamento.query.filter_by(data_hora=ontem).first())

        # Horário fora da grade (07:00, 18:00 e 10:30)
        dia_util = self.proximo_dia_util()
        for hora, minuto in ((7, 0), (18, 0), (10, 30), (22, 0)):
            dt_invalido = datetime(dia_util.year, dia_util.month, dia_util.day, hora, minuto)
            self._agendar_post(dt_invalido)
            self.assertIsNone(Agendamento.query.filter_by(data_hora=dt_invalido).first())

        # Fim de semana (próximo sábado e domingo)
        candidato = date.today() + timedelta(days=1)
        while candidato.weekday() != 5:
            candidato += timedelta(days=1)
        sabado = datetime(candidato.year, candidato.month, candidato.day, 10, 0)
        domingo = sabado + timedelta(days=1)
        self._agendar_post(sabado)
        self._agendar_post(domingo)
        self.assertEqual(Agendamento.query.count(), 0)

    def test_feriados_nacionais_br_100_ocupados_e_bloqueiam_post(self) -> None:
        paciente = self.criar_paciente()
        self.login(paciente.email)

        feriados_alvo = [
            ("Natal", self._proxima_data_feriado(12, 25)),
            ("Consciência Negra", self._proxima_data_feriado(11, 20)),
            ("Sexta-Feira Santa", self._proxima_sexta_santa()),
        ]
        for nome_esperado, data_feriado in feriados_alvo:
            with self.subTest(feriado=nome_esperado, data=data_feriado.isoformat()):
                self.assertIsNotNone(verificar_feriado_br(data_feriado))
                info = obter_agenda_dia(data_feriado)
                self.assertTrue(info["bloqueado"])
                self.assertEqual(info["ocupacao_percentual"], 100)
                self.assertEqual(info["slots_disponiveis"], 0)
                self.assertTrue(all(not s["disponivel"] for s in info["slots"]))
                self.assertTrue(all(s["status"] == "ocupado" for s in info["slots"]))

                dt_feriado = datetime(data_feriado.year, data_feriado.month, data_feriado.day, 10, 0)
                self._agendar_post(dt_feriado)
                self.assertIsNone(
                    Agendamento.query.filter_by(data_hora=dt_feriado).first()
                )

    def test_bloqueio_manual_profissional_100_ocupado_e_impede_agendamento(self) -> None:
        profissional = self.criar_profissional()
        paciente = self.criar_paciente()
        data_bloqueio = self.proximo_dia_util(min_dias=5)

        # Profissional cadastra bloqueio manual pelo painel
        self.login(profissional.email)
        csrf_token = self.obter_csrf_token("/painel")
        resp = self.client.post(
            "/painel/bloqueios",
            data={
                "csrf_token": csrf_token,
                "data": data_bloqueio.isoformat(),
                "motivo": "Congresso de Psicologia",
            },
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIsNotNone(Bloqueio.query.filter_by(data=data_bloqueio).first())
        self.logout()

        # Verifica agenda 100% ocupada
        info = obter_agenda_dia(data_bloqueio)
        self.assertTrue(info["bloqueado"])
        self.assertEqual(info["ocupacao_percentual"], 100)
        self.assertEqual(info["slots_disponiveis"], 0)
        self.assertIn("Congresso de Psicologia", info["motivo_bloqueio"])
        self.assertTrue(all(not s["disponivel"] for s in info["slots"]))

        # Paciente não consegue agendar no dia bloqueado
        self.login(paciente.email)
        dt_bloqueado = datetime(data_bloqueio.year, data_bloqueio.month, data_bloqueio.day, 11, 0)
        self._agendar_post(dt_bloqueado)
        self.assertIsNone(Agendamento.query.filter_by(data_hora=dt_bloqueado).first())

    def test_cancelamento_paciente_libera_slot_e_permissoes(self) -> None:
        paciente1 = self.criar_paciente(email="dono@exemplo.test")
        paciente2 = self.criar_paciente(email="terceiro@exemplo.test")
        profissional = self.criar_profissional()
        slot = self.proximo_slot_util(hora=15)

        # Dono agenda
        self.login(paciente1.email)
        self._agendar_post(slot)
        ag = Agendamento.query.filter_by(data_hora=slot, status="confirmado").first()
        self.assertIsNotNone(ag)
        assert ag is not None
        ag_id = ag.id

        # Próprio paciente cancela
        csrf_cancelar = self.obter_csrf_token("/agenda")
        resp_canc = self.client.post(
            f"/agendamentos/{ag_id}/cancelar",
            data={"csrf_token": csrf_cancelar, "origem": "agenda"},
            follow_redirects=False,
        )
        self.assertEqual(resp_canc.status_code, 302)
        db.session.refresh(ag)
        self.assertEqual(ag.status, "cancelado")

        # Slot volta a ficar disponível para outro paciente
        dia = obter_agenda_dia(slot.date())
        slots_por_hora = {s["hora_str"]: s for s in dia["slots"]}
        self.assertTrue(slots_por_hora["15:00"]["disponivel"])
        self.logout()

        # Novo paciente reserva o mesmo horário
        self.login(paciente2.email)
        self._agendar_post(slot)
        ag2 = Agendamento.query.filter_by(
            data_hora=slot, usuario_id=paciente2.id, status="confirmado"
        ).first()
        self.assertIsNotNone(ag2)
        assert ag2 is not None
        ag2_id = ag2.id
        self.logout()

        # Terceiro (paciente1) tenta cancelar reserva de paciente2 -> 403
        self.login(paciente1.email)
        csrf_p1 = self.obter_csrf_token("/agenda")
        resp_403 = self.client.post(
            f"/agendamentos/{ag2_id}/cancelar",
            data={"csrf_token": csrf_p1, "origem": "agenda"},
            follow_redirects=False,
        )
        self.assertEqual(resp_403.status_code, 403)
        db.session.refresh(ag2)
        self.assertEqual(ag2.status, "confirmado")
        self.logout()

        # Profissional consegue cancelar qualquer agendamento
        self.login(profissional.email)
        csrf_prof = self.obter_csrf_token("/painel")
        resp_prof = self.client.post(
            f"/agendamentos/{ag2_id}/cancelar",
            data={"csrf_token": csrf_prof, "origem": "painel"},
            follow_redirects=False,
        )
        self.assertEqual(resp_prof.status_code, 302)
        self.assertIn("/painel", resp_prof.headers["Location"])
        db.session.refresh(ag2)
        self.assertEqual(ag2.status, "cancelado")
