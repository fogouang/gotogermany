"""
app/modules/live_session/router.py

Pont audio WebSocket entre un candidat et un examinateur humain (mode
"live_examiner" du Sprechen). Ne fait AUCUN appel a un LLM/Live provider —
relais brut de bytes audio entre les deux WebSocket connectees a la meme
LiveSession. Remplace, pour ce mode, le point ou sprechen_agent/router.py
appelle Gemini Live.

Ne touche pas au module sprechen_agent existant (mode solo IA) — fichier
entierement separe.

Chat texte (ajout) : relais brut "chat_message" entre les deux WebSocket,
EXACTEMENT comme l'audio/vidéo — aucune persistance en DB, les messages
ne servent que pendant l'appel en cours et disparaissent avec lui.

Mode groupe (ajout) : plusieurs candidats dans le meme live. Chaque candidat
garde SA LiveSession (notes, historique, statut individuels) ; les sessions
d'un meme groupe partagent un group_id, donc un seul bridge. Tout le monde
entend tout le monde (format examen en binome). En mode groupe UNIQUEMENT,
chaque frame binaire relayee est prefixee d'1 octet = slot de l'emetteur
(0 = examinateur, 1..n = candidats). En solo (group_id NULL), le protocole
binaire est strictement inchange.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.routing import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.dependencies import CurrentUser, get_current_user_ws
from app.modules.users.models import User
from app.shared.database.session import get_db

from .models import LiveSession
from .schemas import (
    CreateGroupLiveSessionRequest,
    CreateLiveSessionRequest,
    LiveSessionListResponse,
    LiveSessionResponse,
    SubjectContentResponse,
    SubmitNotesRequest,
)
from .service import LiveSessionService

router = APIRouter()

EXAMINER_SLOT = 0


class _SessionEnded(Exception):
    pass


@dataclass
class _Bridge:
    """
    Etat partage d'une LiveSession (ou d'un groupe de LiveSession) en cours,
    le temps que les parties soient connectees — vit en memoire process,
    pas en base.

    Suppose un seul worker/process (coherent avec le deploiement Docker
    Compose actuel, un seul conteneur backend). Si un jour plusieurs
    workers/instances sont necessaires, remplacer ce dict en memoire par
    un relais Redis pub/sub — mais inutile de complexifier avant d'en
    avoir besoin.
    """
    is_group: bool = False
    examiner_ws: WebSocket | None = None
    # live_session_id du candidat -> sa WebSocket
    student_ws: dict[UUID, WebSocket] = field(default_factory=dict)
    # live_session_id -> slot (1..n), deterministe (created_at, id)
    slots: dict[UUID, int] = field(default_factory=dict)
    members: list[LiveSession] = field(default_factory=list)
    names: dict[UUID, str] = field(default_factory=dict)
    ready: set[UUID] = field(default_factory=set)
    left: set[UUID] = field(default_factory=set)
    live: bool = False

    def sockets_except(self, exclude: WebSocket | None = None) -> list[WebSocket]:
        sockets = [self.examiner_ws] if self.examiner_ws is not None else []
        sockets.extend(self.student_ws.values())
        return [ws for ws in sockets if ws is not exclude]


_bridges: dict[UUID, _Bridge] = {}


async def _attach_bridge(
    service: LiveSessionService, key: UUID, members: list[LiveSession]
) -> _Bridge:
    # Noms resolus AVANT de toucher au dict : aucun await entre le get et le
    # set, sinon deux connexions simultanees pourraient creer deux bridges.
    names = await service.participant_names(members)
    bridge = _bridges.get(key)
    if bridge is None:
        bridge = _Bridge(is_group=members[0].group_id is not None)
        _bridges[key] = bridge
    bridge.members = members
    bridge.names = names
    bridge.slots = {m.id: index + 1 for index, m in enumerate(members)}
    return bridge


def _cleanup_bridge(key: UUID, bridge: _Bridge) -> None:
    """Supprime le bridge de la memoire une fois que plus personne n'est connecte."""
    if bridge.examiner_ws is None and not bridge.student_ws:
        _bridges.pop(key, None)


def _detach_student(bridge: _Bridge, live_session_id: UUID, websocket: WebSocket) -> None:
    # On ne retire que si c'est bien CETTE socket (cas d'une reconnexion qui
    # aurait deja remplace l'ancienne).
    if bridge.student_ws.get(live_session_id) is websocket:
        bridge.student_ws.pop(live_session_id, None)
        bridge.ready.discard(live_session_id)
        bridge.left.add(live_session_id)


async def _broadcast(bridge: _Bridge, payload: dict, exclude: WebSocket | None = None) -> None:
    data = json.dumps(payload)
    for ws in bridge.sockets_except(exclude):
        try:
            await ws.send_text(data)
        except Exception:  # noqa: BLE001
            pass


async def _relay_bytes(bridge: _Bridge, raw: bytes, sender_slot: int, sender_ws: WebSocket) -> None:
    """Solo : octets bruts, inchange. Groupe : 1 octet de slot + octets bruts."""
    frame = bytes([sender_slot]) + raw if bridge.is_group else raw
    for ws in bridge.sockets_except(sender_ws):
        try:
            await ws.send_bytes(frame)
        except Exception:  # noqa: BLE001
            pass


async def _relay_chat_message(
    bridge: _Bridge, text: str, sender_role: str, sender_slot: int, sender_ws: WebSocket
) -> None:
    """Relais brut, pas de persistance — les messages n'existent que le
    temps de l'appel, exactement comme les octets audio/vidéo."""
    if not text:
        return
    await _broadcast(
        bridge,
        {"type": "chat_message", "text": text, "from": sender_role, "slot": sender_slot},
        exclude=sender_ws,
    )


async def _broadcast_participants(bridge: _Bridge) -> None:
    """Liste a jour des participants, envoyee a tous a chaque arrivee/depart :
    le client s'en sert pour afficher les noms et associer slot -> personne."""
    if not bridge.members:
        return
    examiner_id = bridge.members[0].examiner_id
    participants = [{
        "slot": EXAMINER_SLOT,
        "role": "examiner",
        "user_id": str(examiner_id),
        "name": bridge.names.get(examiner_id),
        "connected": bridge.examiner_ws is not None,
    }]
    for member in bridge.members:
        participants.append({
            "slot": bridge.slots[member.id],
            "role": "student",
            "live_session_id": str(member.id),
            "user_id": str(member.student_id),
            "name": bridge.names.get(member.student_id),
            "connected": member.id in bridge.student_ws,
            "ready": member.id in bridge.ready,
        })
    await _broadcast(
        bridge,
        {"type": "participants", "is_group": bridge.is_group, "participants": participants},
    )


async def _maybe_start_live(
    service: LiveSessionService, bridge: _Bridge, force: bool = False
) -> None:
    """Passe en live quand tous les candidats attendus (non partis) sont
    prets, ou immediatement si l'examinateur force avec start_live.
    En solo : un seul candidat attendu, donc comportement identique a avant."""
    if bridge.live or not bridge.student_ws:
        return
    if not force:
        expected = set(bridge.slots) - bridge.left
        if not expected or not expected.issubset(bridge.ready):
            return
    bridge.live = True
    for student_session_id in list(bridge.student_ws):
        await service.mark_live(student_session_id)
    # Envoye a tous (candidats ET examinateur) — sans ça, un candidat
    # resterait bloque sur l'ecran de prepa.
    await _broadcast(bridge, {"type": "live_started"})


# ---------------------------------------------------------------------------
# Endpoint candidat
# ---------------------------------------------------------------------------

@router.websocket("/ws/{live_session_id}/student")
async def live_session_student_ws(
    websocket: WebSocket,
    live_session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_ws),
) -> None:
    service = LiveSessionService(db)
    session = await service.get_or_404(live_session_id)
    if session.student_id != current_user.id:
        await websocket.close(code=4403)
        return

    members = await service.get_group_members(session)
    key = service.bridge_key(session)

    await websocket.accept()
    bridge = await _attach_bridge(service, key, members)
    bridge.student_ws[live_session_id] = websocket
    bridge.left.discard(live_session_id)
    my_slot = bridge.slots[live_session_id]

    # Le chrono de prépa démarre à la connexion du candidat — waiting -> preparing
    await service.mark_preparing(live_session_id)

    # Prepa unique 20min/3 Teile — pas de decoupage par Teil ici, contrairement
    # au mode IA. duration_minutes en dur pour l'instant ; a terme pourrait
    # venir du sujet, une fois le fix du prep_period unifie fait cote contenu.
    # ⚠️ TEMPORAIRE POUR TEST : 1 au lieu de 20 — remettre à 20 avant la prod !
    await websocket.send_text(json.dumps({"type": "preparation_started", "duration_minutes": 1}))
    await _broadcast_participants(bridge)

    # Candidat qui rejoint un groupe deja passe en live (examinateur a force
    # le demarrage) : il bascule directement en live.
    if bridge.live:
        await service.mark_live(live_session_id)
        await websocket.send_text(json.dumps({"type": "live_started"}))

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                raise WebSocketDisconnect()

            raw_bytes = message.get("bytes")
            if raw_bytes is not None:
                await _relay_bytes(bridge, raw_bytes, my_slot, websocket)
                continue

            raw_text = message.get("text")
            if raw_text is None:
                continue
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError:
                continue

            msg_type = payload.get("type")
            if msg_type == "ready_to_start":
                bridge.ready.add(live_session_id)
                await _broadcast(bridge, {"type": "student_ready", "slot": my_slot})
                await _maybe_start_live(service, bridge)
            elif msg_type == "chat_message":
                await _relay_chat_message(
                    bridge, payload.get("text", ""), "student", my_slot, websocket
                )
            elif msg_type == "end_session":
                # En groupe : ne termine QUE la session de ce candidat.
                await service.mark_ended(live_session_id)
                raise _SessionEnded()

    except (_SessionEnded, WebSocketDisconnect):
        _detach_student(bridge, live_session_id, websocket)
        await _broadcast(bridge, {"type": "peer_left", "role": "student", "slot": my_slot})
        await service.mark_ended(live_session_id)
        await _broadcast_participants(bridge)
        # Un candidat qui part ne doit pas bloquer le demarrage des autres.
        await _maybe_start_live(service, bridge)
    finally:
        _detach_student(bridge, live_session_id, websocket)
        _cleanup_bridge(key, bridge)


# ---------------------------------------------------------------------------
# Endpoint examinateur
# ---------------------------------------------------------------------------

@router.websocket("/ws/{live_session_id}/examiner")
async def live_session_examiner_ws(
    websocket: WebSocket,
    live_session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_ws),
) -> None:
    """En groupe, l'examinateur se connecte avec l'id de N'IMPORTE QUELLE
    session du groupe : le bridge est resolu via group_id."""
    service = LiveSessionService(db)
    session = await service.get_or_404(live_session_id)
    if session.examiner_id != current_user.id:
        await websocket.close(code=4403)
        return

    members = await service.get_group_members(session)
    key = service.bridge_key(session)

    await websocket.accept()
    bridge = await _attach_bridge(service, key, members)
    bridge.examiner_ws = websocket

    await _broadcast_participants(bridge)
    # Examinateur arrive apres le passage en live : il doit le savoir aussi.
    if bridge.live:
        await websocket.send_text(json.dumps({"type": "live_started"}))

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                raise WebSocketDisconnect()

            raw_bytes = message.get("bytes")
            if raw_bytes is not None:
                await _relay_bytes(bridge, raw_bytes, EXAMINER_SLOT, websocket)
                continue

            raw_text = message.get("text")
            if raw_text is None:
                continue
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError:
                continue

            msg_type = payload.get("type")
            if msg_type == "end_session":
                await service.mark_group_ended(members)
                raise _SessionEnded()
            elif msg_type == "chat_message":
                await _relay_chat_message(
                    bridge, payload.get("text", ""), "examiner", EXAMINER_SLOT, websocket
                )
            elif msg_type == "start_live":
                # Force le demarrage avec les candidats presents, sans
                # attendre que tous aient envoye ready_to_start.
                await _maybe_start_live(service, bridge, force=True)

    except (_SessionEnded, WebSocketDisconnect):
        if bridge.examiner_ws is websocket:
            bridge.examiner_ws = None
        await _broadcast(bridge, {"type": "peer_left", "role": "examiner", "slot": EXAMINER_SLOT})
        await service.mark_group_ended(members)
    finally:
        if bridge.examiner_ws is websocket:
            bridge.examiner_ws = None
        _cleanup_bridge(key, bridge)


# ---------------------------------------------------------------------------
# Endpoints REST
# ---------------------------------------------------------------------------

@router.post("", response_model=LiveSessionResponse)
async def create_live_session(
    payload: CreateLiveSessionRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LiveSessionResponse:
    """Lancée par l'examinateur (staff du centre) — vérifie rôle,
    appartenance au même centre, et que le sujet a bien un module Sprechen."""
    service = LiveSessionService(db)
    session = await service.create_session(
        examiner_id=current_user.id,
        student_id=payload.student_id,
        subject_id=payload.subject_id,
    )
    return await service.to_response(session)


@router.post("/group", response_model=LiveSessionListResponse)
async def create_group_live_session(
    payload: CreateGroupLiveSessionRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LiveSessionListResponse:
    """Live de groupe : une LiveSession par candidat, même group_id, même
    sujet. Mêmes vérifications que la création solo, pour chaque candidat."""
    service = LiveSessionService(db)
    sessions = await service.create_group_session(
        examiner_id=current_user.id,
        student_ids=payload.student_ids,
        subject_id=payload.subject_id,
    )
    return LiveSessionListResponse(
        items=await service.to_response_list(sessions), total=len(sessions)
    )


@router.patch("/{live_session_id}/notes", response_model=LiveSessionResponse)
async def submit_examiner_notes(
    live_session_id: UUID,
    payload: SubmitNotesRequest,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LiveSessionResponse:
    """L'examinateur rédige/complète ses notes — pendant ou après la
    session. Visibles côté student dès que la session est "ended"."""
    service = LiveSessionService(db)
    session = await service.submit_notes(
        live_session_id=live_session_id,
        examiner_id=current_user.id,
        notes=payload.notes,
    )
    return await service.to_response(session)


@router.get("/mine", response_model=LiveSessionListResponse)
async def get_my_live_sessions(
    current_user: CurrentUser,
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> LiveSessionListResponse:
    """Côté student : historique de ses sessions live, notes de
    l'examinateur incluses une fois la session terminée."""
    service = LiveSessionService(db)
    items, total = await service.list_for_student(current_user.id, limit=limit, offset=offset)
    return LiveSessionListResponse(items=await service.to_response_list(items), total=total)


@router.get("/launched", response_model=LiveSessionListResponse)
async def get_launched_live_sessions(
    current_user: CurrentUser,
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> LiveSessionListResponse:
    """Côté examinateur : sessions qu'il/elle a lancées."""
    service = LiveSessionService(db)
    items, total = await service.list_for_examiner(current_user.id, limit=limit, offset=offset)
    return LiveSessionListResponse(items=await service.to_response_list(items), total=total)


@router.get("/{live_session_id}", response_model=LiveSessionResponse)
async def get_live_session(
    live_session_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LiveSessionResponse:
    """Accessible au candidat ou à l'examinateur concerné par cette session.
    Déclarée en DERNIER parmi les routes GET : FastAPI matche dans l'ordre
    de déclaration, donc un chemin dynamique comme celui-ci doit toujours
    venir après les routes statiques ("/mine", "/launched"), sinon il les
    intercepterait en premier (live_session_id="mine" -> échec UUID)."""
    service = LiveSessionService(db)
    session = await service.get_or_404(live_session_id)
    if current_user.id not in (session.examiner_id, session.student_id):
        raise HTTPException(status_code=403, detail="Vous n'avez pas accès à cette session.")
    return await service.to_response(session)


@router.get("/{live_session_id}/group", response_model=LiveSessionListResponse)
async def get_live_session_group(
    live_session_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> LiveSessionListResponse:
    """Côté examinateur : toutes les sessions du groupe (une par candidat),
    pour noter chacun via PATCH /{id}/notes. Réservé à l'examinateur, car
    la réponse contient les notes de tous les candidats."""
    service = LiveSessionService(db)
    session = await service.get_or_404(live_session_id)
    if current_user.id != session.examiner_id:
        raise HTTPException(status_code=403, detail="Vous n'avez pas accès à cette session.")
    members = await service.get_group_members(session)
    return LiveSessionListResponse(
        items=await service.to_response_list(members), total=len(members)
    )


@router.get("/{live_session_id}/subject", response_model=SubjectContentResponse)
async def get_live_session_subject(
    live_session_id: UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SubjectContentResponse:
    """Contenu du sujet Sprechen (instructions/thèmes/points par Teil) —
    ce qui manquait jusqu'ici : le candidat et l'examinateur ne recevaient
    aucune information sur le sujet réellement sélectionné pour la session."""
    service = LiveSessionService(db)
    session = await service.get_or_404(live_session_id)
    if current_user.id not in (session.examiner_id, session.student_id):
        raise HTTPException(status_code=403, detail="Vous n'avez pas accès à cette session.")

    content = await service.get_subject_content(live_session_id)
    return SubjectContentResponse.model_validate(content)