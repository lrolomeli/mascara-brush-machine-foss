"""Tests del cerrojo de instancia unica (un solo dueno del PLC)."""

from __future__ import annotations

from hmi.core.instance_lock import InstanceLock


def test_solo_un_dueno_a_la_vez():
    primero = InstanceLock("ma1-test-lock-a")
    segundo = InstanceLock("ma1-test-lock-a")
    try:
        assert primero.acquire() is True
        assert primero.held is True
        assert segundo.acquire() is False
    finally:
        segundo.release()
        primero.release()

    assert primero.held is False
    assert segundo.acquire() is True
    segundo.release()


def test_acquire_es_idempotente():
    cerrojo = InstanceLock("ma1-test-lock-b")
    try:
        assert cerrojo.acquire() is True
        assert cerrojo.acquire() is True
        assert cerrojo.held is True
    finally:
        cerrojo.release()
        cerrojo.release()

    assert cerrojo.held is False
