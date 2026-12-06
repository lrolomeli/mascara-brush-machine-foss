"""Tests de la autoridad de mando (lease) con reloj falso, sin esperas."""

from __future__ import annotations

import pytest
from hmi.core.lease import LeaseManager, TakeResult


class FakeClock:
    """Reloj monotono controlado por el test."""

    def __init__(self, start: float = 100.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def crear(timeout_s: float = 10.0, preempt_s: float = 30.0):
    clock = FakeClock()
    return LeaseManager(timeout_s=timeout_s, preempt_s=preempt_s,
                        clock=clock), clock


def test_el_primero_que_llega_manda():
    lease, _clock = crear()

    assert lease.take("movil") == TakeResult.GRANTED
    assert lease.can_control("movil") is True
    assert lease.can_control("panel") is False
    assert lease.take("tablet") == TakeResult.REFUSED


def test_renovar_mantiene_el_mando():
    lease, clock = crear()

    assert lease.take("movil") == TakeResult.GRANTED
    for _ in range(3):
        clock.advance(5)
        assert lease.renew("movil") is True

    assert lease.can_control("movil") is True
    assert lease.renew("otro") is False


def test_caduca_sin_heartbeat():
    lease, clock = crear(timeout_s=10)

    assert lease.take("movil") == TakeResult.GRANTED
    clock.advance(11)

    assert lease.can_control("movil") is False
    assert lease.status().holder is None
    assert lease.take("tablet") == TakeResult.GRANTED


def test_estado_expone_caducidad():
    lease, clock = crear(timeout_s=10)

    lease.take("movil")
    clock.advance(4)
    status = lease.status()

    assert status.holder == "movil"
    assert status.holder_is_local is False
    assert status.expires_in == pytest.approx(6.0)
    assert status.free is False


def test_panel_local_preempta_tras_el_aviso():
    lease, clock = crear(timeout_s=60, preempt_s=30)

    assert lease.take("movil") == TakeResult.GRANTED
    assert lease.take("panel", local=True) == TakeResult.PENDING
    assert lease.can_control("movil") is True  # sigue dentro durante el aviso

    clock.advance(30)
    assert lease.can_control("panel") is True
    assert lease.can_control("movil") is False
    assert lease.status().holder_is_local is True


def test_el_remoto_no_evita_la_preempcion_renovando():
    lease, clock = crear(timeout_s=60, preempt_s=30)

    lease.take("movil")
    assert lease.take("panel", local=True) == TakeResult.PENDING
    clock.advance(20)
    assert lease.renew("movil") is True  # sigue vivo, pero no evita el relevo

    clock.advance(10)
    assert lease.can_control("panel") is True


def test_el_remoto_puede_ceder_antes_del_aviso():
    lease, _clock = crear()

    lease.take("movil")
    assert lease.take("panel", local=True) == TakeResult.PENDING
    assert lease.release("movil") is True

    assert lease.can_control("panel") is True
    assert lease.status().pending is None


def test_el_panel_local_no_se_puede_arrebatar():
    lease, _clock = crear()

    lease.take("panel", local=True)
    assert lease.take("movil") == TakeResult.REFUSED
    assert lease.take("panel2", local=True) == TakeResult.REFUSED
    assert lease.can_control("panel") is True


def test_solo_el_titular_puede_soltar():
    lease, _clock = crear()

    lease.take("movil")
    assert lease.release("otro") is False
    assert lease.can_control("movil") is True
    assert lease.release("movil") is True
    assert lease.status().free is True


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        LeaseManager(timeout_s=0)
    with pytest.raises(ValueError):
        LeaseManager(preempt_s=-1)


def test_el_panel_puede_preemptar_de_inmediato():
    lease, _clock = crear(timeout_s=60, preempt_s=30)

    assert lease.take("movil") == TakeResult.GRANTED
    assert lease.take("panel", local=True, force=True) == TakeResult.GRANTED

    assert lease.can_control("panel") is True
    assert lease.can_control("movil") is False
    assert lease.status().pending is None
