from fastapi import APIRouter, Depends

from core.auth import actor, allow
from core.audit import record
from core.db import transaction
from domain import termite_sightings_service as service
from domain.termite_sightings_schemas import (
    AdjudicateSighting, RecountSighting, RegisterSighting)

router = APIRouter()


@router.get('/termite_sightings')
def list_sightings(user=Depends(actor)):
    with transaction() as conn:
        return service.visible_rows(conn, user)


@router.get('/termite_sightings/status')
def sighting_status(user=Depends(actor)):
    with transaction() as conn:
        return service.status_overview(conn)


@router.post('/termite_sightings/register')
def register_sighting(data: RegisterSighting, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.register_sighting(conn, user, data)
        record(conn, user, 'termite_sightings.register')
        return output


@router.post('/termite_sightings/recount')
def recount_sighting(data: RecountSighting, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.recount_sighting(conn, user, data)
        record(conn, user, 'termite_sightings.recount')
        return output


@router.post('/termite_sightings/adjudicate')
def adjudicate_sighting(data: AdjudicateSighting, user=Depends(actor)):
    allow(user, ('reviewer',))
    with transaction() as conn:
        output = service.adjudicate_sighting(conn, user, data)
        record(conn, user, 'termite_sightings.adjudicate')
        return output
