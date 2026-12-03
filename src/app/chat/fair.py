"""Consultas y propuestas administrativas de feria para el chat."""

from typing import Annotated, Literal

from pydantic import Field

from app.changes.ssid_schemas import FairLayoutCreate, FairLayoutPublish, Strict
from app.core.errors import InvalidInput


class FairReference(Strict):
    fair_id: int = Field(gt=0)


class FairPublishArguments(FairLayoutPublish, FairReference):
    pass


class FairCreateProposal(FairLayoutCreate):
    action: Literal["create"] = "create"
    site_name: str


class FairRefreshProposal(FairReference):
    action: Literal["refresh"] = "refresh"
    fair_name: str


class FairPublishProposal(FairPublishArguments):
    action: Literal["publish"] = "publish"
    fair_name: str
    resource_labels: list[str]


FairProposal = Annotated[
    FairCreateProposal | FairRefreshProposal | FairPublishProposal,
    Field(discriminator="action"),
]


async def resolve_fair_tool(name, args, service, actor) -> dict:
    if name == "get_fair_sites":
        return {"sites": [{"id": site["id"], "name": site["name"]}
                          for site in await service.fair_sites(actor)]}
    if name == "prepare_fair_create":
        sites = await service.fair_sites(actor)
        site = next((site for site in sites if site["id"] == args.site_id), None)
        if site is None:
            raise InvalidInput("Elige un sitio disponible en get_fair_sites.")
        proposal = FairCreateProposal(**args.model_dump(), site_name=site["name"])
        return {"proposal": proposal.model_dump()}

    fairs = service.fair_layouts(actor)
    if name == "get_fair_layouts":
        return {"fairs": fairs}
    fair = next((fair for fair in fairs if fair["id"] == args.fair_id), None)
    if fair is None:
        raise InvalidInput("Selecciona una feria existente de get_fair_layouts.")
    if name == "prepare_fair_refresh":
        return {"proposal": FairRefreshProposal(fair_id=fair["id"], fair_name=fair["name"]).model_dump()}

    if name == "get_fair_setup":
        options = await service.fair_layout_options(actor, args.fair_id)
        # Los datos de contacto de usuarios no se envían al proveedor.
        return {key: options[key] for key in ("aps", "networks", "security_profiles")}

    data = FairLayoutPublish.model_validate(args.model_dump(exclude={"fair_id"}))
    payload, options = await service.check_fair_publication(actor, args.fair_id, data)
    selected_aps = set(payload.ap_ids)
    labels = [f"AP · {ap['name']}" for ap in options["aps"] if ap["id"] in selected_aps]
    network_names = {network["id"]: network["name"] for network in options["networks"]}
    labels.extend(f"VLAN {network.tag} · {network.parent_interface} · {network_names[network.id]}"
                  for network in payload.networks)
    labels.extend(f"Perfil Wi-Fi · {profile}" for profile in payload.security_profiles)
    labels.extend(f"Operador · usuario {user_id}" for user_id in payload.user_ids)
    proposal = FairPublishProposal(
        fair_id=args.fair_id, fair_name=fair["name"], resource_labels=labels, **data.model_dump()
    )
    return {"proposal": proposal.model_dump()}
