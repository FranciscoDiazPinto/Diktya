import { StrictMode } from "react";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App.jsx";
import { client, supervisor, admin, mockFetch, response } from "./fixtures.js";
async function login(fetcher, user = client) {
  const ui = render(
    <StrictMode>
      <App fetcher={fetcher} />
    </StrictMode>,
  );
  fireEvent.click(
    await screen.findByRole("button", { name: "Iniciar sesión · Equipo" }),
  );
  fireEvent.change(screen.getByLabelText("Correo electrónico"), {
    target: { value: user.email },
  });
  fireEvent.change(screen.getByLabelText("Contraseña", { exact: true }), {
    target: { value: "synthetic-password" },
  });
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "Ingresar" })));
  await screen.findByRole("button", { name: "Cerrar sesión" });
  return ui;
}
beforeEach(() => {
  history.replaceState(null, "", "#overview");
  localStorage.clear();
  sessionStorage.clear();
});
describe("React application with the real feature controllers", () => {
  it("restores the workspace on reload through the browser session", async () => {
    const first = mockFetch(admin);
    const ui = await login(first, admin);
    const [, loginRequest] = first.mock.calls.find(([path]) => path === "/auth/login");
    expect(loginRequest.headers["X-Netbot-Browser"]).toBe("1");
    ui.unmount();

    const reloaded = mockFetch(admin, (path, options) => {
      if (path === "/auth/session") return first("/auth/login", options);
    });
    render(<StrictMode><App fetcher={reloaded} /></StrictMode>);
    await screen.findByRole("button", {name: "Cerrar sesión"});
    expect(reloaded.mock.calls.some(([path]) => path === "/auth/login")).toBe(false);
    expect(localStorage.getItem("netbot_tokens")).toBeNull();
  });

  it("keeps the team login on reload when the session cannot be restored", async () => {
    const fetcher = mockFetch(admin);
    const ui = await login(fetcher, admin);
    ui.unmount();
    render(<App fetcher={fetcher} />);
    await screen.findByLabelText("Correo electrónico");
    expect(screen.queryByRole("button", {name: "Cerrar sesión"})).toBeNull();
  });

  it("shows field-specific feedback for account creation and editing", async () => {
    history.replaceState(null, "", "#users");
    const fetcher = mockFetch(admin, (path, options) => {
      if (path === "/admin/users" && options.method === "POST") {
        return response({detail: "Correo registrado", errors: {email: "Correo registrado"}}, 409);
      }
      if (path === "/admin/users/3" && options.method === "PATCH") {
        return response({detail: "Nombre inválido", errors: {full_name: "Nombre inválido"}}, 422);
      }
      if (path === "/admin/users") return response([{...admin, is_active: true}]);
    });
    await login(fetcher, admin);
    const form = screen.getByRole("form", {name: "Nuevo usuario"});
    const email = within(form).getByLabelText("Correo");
    fireEvent.change(email, {target: {value: "admin@example.test"}});
    fireEvent.change(within(form).getByLabelText("Contraseña"), {target: {value: "password-for-test"}});
    await act(async () => fireEvent.submit(form));
    expect(within(form).getByText("Correo registrado")).toBeVisible();
    expect(email).toHaveAttribute("aria-invalid", "true");
    expect(email).toHaveFocus();

    fireEvent.click(await screen.findByRole("button", {name: "Editar"}));
    const edit = screen.getByRole("form", {name: "Editar admin@example.test"});
    expect(within(edit).queryByText("Correo registrado")).toBeNull();
    await act(async () => fireEvent.submit(edit));
    expect(within(edit).getByText("Nombre inválido")).toBeVisible();
    expect(within(edit).getByLabelText("Nombre")).toHaveAccessibleDescription("Nombre inválido");
  });

  it("assigns, comments, closes with a reason and shows the event actor", async () => {
    history.replaceState(null, "", "#tickets-panel");
    const ticket = {id: 12, summary: "AP sin enlace", description: "Prueba", source: "manual",
                    criticality: "media", status: "resolved", version: 0, assignee_id: null};
    const events = [];
    const add = (kind, note) => events.push({kind, note, status: ticket.status, actor_id: admin.id,
                                            created_at: "2026-11-30T13:00:00Z"});
    const base = "/api/v1/tickets";
    const fetcher = mockFetch(admin, (path, options) => {
      if (path.split("?")[0] === base) return response([{...ticket}]);
      if (path === `${base}/12/assign`) {
        ticket.assignee_id = admin.id;
        ticket.version++;
        add("assignment", "Asignación de prueba");
        return response({...ticket});
      }
      if (path === `${base}/12/comments`) {
        add("comment", JSON.parse(options.body).note);
        return response({}, 201);
      }
      if (path === `${base}/12` && options.method === "PATCH") {
        const change = JSON.parse(options.body);
        ticket.status = change.status;
        ticket.resolution = change.note;
        add("status", change.note);
        return response({...ticket});
      }
      if (path === `${base}/12`) return response({events});
    });
    await login(fetcher, admin);
    const take = await screen.findByRole("button", {name: "Asignármelo"});
    await act(async () => fireEvent.click(take));
    await screen.findByText("Asignado a ti");
    fireEvent.change(screen.getByLabelText("Motivo o comentario"), {target: {value: "Se revisó el puerto"}});
    await act(async () => fireEvent.click(screen.getByRole("button", {name: "Comentar"})));
    await waitFor(() => expect(events.map(event => event.kind)).toEqual(["assignment", "comment"]));
    fireEvent.change(screen.getByLabelText("Nuevo estado del ticket"), {target: {value: "closed"}});
    const note = screen.getByLabelText("Nota de seguimiento");
    fireEvent.change(note, {target: {value: "ok"}});
    fireEvent.submit(note.closest("form"));
    expect(await screen.findByText(/Indica un motivo de al menos 5 caracteres/)).toBeVisible();
    expect(ticket.status).toBe("resolved");
    fireEvent.change(note, {target: {value: "Se restableció el enlace"}});
    fireEvent.submit(note.closest("form"));
    await screen.findByText("Resolución: Se restableció el enlace");
    fireEvent.click(screen.getByRole("button", {name: "Ver seguimiento"}));
    expect(await screen.findByText(/Comentario.*Usuario #3.*Se revisó el puerto/)).toBeVisible();
    expect(screen.getByText(/Cerrado.*Usuario #3.*Se restableció el enlace/)).toBeVisible();
  });

  it("prepares and confirms selected VLAN batch rows from provisioning", async () => {
    const changes = "/api/v1/changes";
    const batch = {
      id: "batch-1", status: "preview", revision: "reviewed",
      expires_at: new Date(Date.now() + 60_000).toISOString(),
      rows: [{row_number: 1, ssid: "Invitados", target_vlan: 30, impact: "Reconexión breve.", errors: []}],
      results: [],
    };
    const fetcher = mockFetch(admin, path => {
      if (path === `${changes}/wifi-scopes`) return response([{id: 7, name: "Feria"}]);
      if (path === `${changes}/wifi-scopes/7/options`) {
        return response({networks: [{id: "net-30", tag: 30, parent_interface: "igc1"}],
                         security_profiles: [], aps: [], simulated: false});
      }
      if (path === `${changes}/wifi-scopes/7/ssids`) return response([{id: "ssid-1", ssid: "Invitados"}]);
      if (path === `${changes}/ssid-vlan-batches?scope_id=7`) return response([]);
      if (path === `${changes}/ssid-vlan-batches/preview`) return response(batch);
      if (path === `${changes}/ssid-vlan-batches/batch-1/confirm`) return response({...batch, status: "confirmed"});
    });
    history.replaceState(null, "", "#provisioning");
    await login(fetcher, admin);
    const scope = document.querySelector("#changes-scope");
    await waitFor(() => expect(scope.options).toHaveLength(2));
    fireEvent.change(scope, {target: {value: "7"}});
    const add = screen.getByRole("button", {name: "Agregar selección al lote"});
    await waitFor(() => expect(add).toBeEnabled());
    fireEvent.change(document.querySelector("#vlan-change-ssid"), {target: {value: "ssid-1"}});
    fireEvent.change(document.querySelector("#vlan-change-network"), {target: {value: "net-30"}});
    fireEvent.change(document.querySelector("#vlan-change-purpose"), {target: {value: "Prueba"}});
    fireEvent.click(add);
    fireEvent.click(screen.getByRole("button", {name: "Revisar lote"}));
    const row = await screen.findByRole("checkbox", {name: /Fila 1: Invitados/});
    const confirm = screen.getByRole("button", {name: "Confirmar filas del lote"});
    expect(confirm).toBeDisabled();
    fireEvent.click(row);
    fireEvent.click(confirm);
    await screen.findByText(/Aprobación registrada. Consulta el Registro de cambios/);
    const [, request] = fetcher.mock.calls.find(([path]) => path.endsWith("/batch-1/confirm"));
    expect(JSON.parse(request.body)).toEqual({revision: "reviewed", row_numbers: [1]});
  });

  it("starts a catalog and publishes an explicitly reviewed SSID", async () => {
    const base = "/api/v1/changes/wifi-scopes";
    const candidate = {external_id: "ssid-1", ssid: "Invitados", vlan_tag: 30};
    let started = false, registered = false;
    const fetcher = mockFetch(admin, path => {
      if (path === base) return response([{id: 7, name: "Feria"}]);
      if (path === `${base}/7/options`) return response({networks: [], security_profiles: [], aps: []});
      if (path === `${base}/7/catalog/start`) {
        started = true;
        return response({});
      }
      if (path === `${base}/7/catalog/approve`) {
        registered = true;
        return response({id: 1}, 201);
      }
      if (path === `${base}/7/catalog`) {
        return response({status: started ? "active" : "not_started",
                         candidates: started ? [{...candidate, present: true, registered}] : []});
      }
    });
    history.replaceState(null, "", "#provisioning");
    await login(fetcher, admin);
    const scope = document.querySelector("#ssid-scope");
    await waitFor(() => expect(scope.options).toHaveLength(2));
    fireEvent.change(scope, {target: {value: "7"}});
    const refresh = screen.getByRole("button", {name: "Revisar cierre del ámbito"});
    await waitFor(() => expect(refresh).toBeEnabled());
    const details = document.querySelector("#fair-catalog");
    details.open = true;
    fireEvent(details, new Event("toggle"));
    const form = await screen.findByRole("form", {name: "Iniciar seguimiento de SSID"});
    fireEvent.change(within(form).getByLabelText(/Fecha y hora de término/), {
      target: {value: "2030-01-02T18:00"},
    });
    fireEvent.submit(form);
    const approve = await screen.findByRole("button", {name: "Incorporar Invitados a Mi red"});
    expect(registered).toBe(false);
    fireEvent.click(approve);
    await screen.findByText("Invitados · VLAN 30 · En Mi red");
    const [, request] = fetcher.mock.calls.find(([path]) => path.endsWith("/catalog/approve"));
    expect(JSON.parse(request.body)).toEqual(candidate);
  });

  it("requires a reviewed closure revision before submitting", async () => {
    const base = "/api/v1/changes/wifi-scopes";
    const preview = {
      event_name: "Feria de prueba",
      accepts_changes: true,
      pending: [{kind: "ssid", id: "plan-1", status: "confirmed"}],
      blockers: [],
      review: [],
      linked_reservations: [{id: 7, releasable: true}],
      revision: "reviewed",
    };
    const fetcher = mockFetch(admin, path => {
      if (path === base) return response([{id: 7, name: "Feria de prueba"}]);
      if (path === `${base}/7/options`) {
        return response({networks: [], security_profiles: [], aps: [], simulated: true});
      }
      if (path === `${base}/7/closure-preview`) return response(preview);
      if (path === `${base}/7/closure-confirm`) {
        return response({...preview, accepts_changes: false, pending: [], linked_reservations: []});
      }
    });
    history.replaceState(null, "", "#provisioning");
    await login(fetcher, admin);
    const card = screen.getByRole("region", {name: "Cierre de feria"});
    expect(within(card).queryByRole("button", {name: "Confirmar cierre del ámbito"})).toBeNull();
    const scope = document.querySelector("#ssid-scope");
    await waitFor(() => expect(scope.options).toHaveLength(2));
    fireEvent.change(scope, {target: {value: "7"}});
    const review = within(card).getByRole("button", {name: "Revisar cierre del ámbito"});
    await waitFor(() => expect(review).toBeEnabled());
    fireEvent.click(review);
    await within(card).findByText("Reserva 7 · Se liberará al confirmar");
    expect(fetcher.mock.calls.some(([path]) => path.endsWith("/closure-confirm"))).toBe(false);
    fireEvent.click(within(card).getByRole("button", {name: "Confirmar cierre del ámbito"}));
    await screen.findByText("Cambios bloqueados para esta feria.");
    const [, request] = fetcher.mock.calls.find(([path]) => path.endsWith("/closure-confirm"));
    expect(JSON.parse(request.body)).toEqual({revision: "reviewed"});
  });

  it("opens the next fair only from a reviewed closed scope and assigns selected staff", async () => {
    const base = "/api/v1/changes/wifi-scopes";
    const administrator = {...admin, permissions: [...admin.permissions, "users:read"]};
    const fetcher = mockFetch(administrator, path => {
      if (path === base) return response([{id: 7, name: "Feria anterior"}]);
      if (path === `${base}/7/options`) {
        return response({networks: [], security_profiles: [], aps: [], accepts_changes: false});
      }
      if (path === `${base}/7/closure-preview`) {
        return response({event_name: "Feria anterior", accepts_changes: false, revision: "reviewed-closed",
                         pending: [], blockers: [], review: [], linked_reservations: []});
      }
      if (path === "/admin/users") return response([{
        id: 8, email: "staff@example.com", full_name: "Técnico de prueba", is_active: true,
        permissions: ["changes:request"],
      }]);
      if (path === `${base}/7/successor`) return response({id: 9, name: "Feria siguiente"}, 201);
    });
    history.replaceState(null, "", "#provisioning");
    await login(fetcher, administrator);
    const scope = document.querySelector("#ssid-scope");
    await waitFor(() => expect(scope.options).toHaveLength(2));
    fireEvent.change(scope, {target: {value: "7"}});
    const preview = screen.getByRole("button", {name: "Revisar cierre del ámbito"});
    await waitFor(() => expect(preview).toBeEnabled());
    expect(screen.queryByRole("form", {name: "Abrir próxima feria"})).toBeNull();
    fireEvent.click(preview);
    const form = await screen.findByRole("form", {name: "Abrir próxima feria"});
    const staff = await within(form).findByRole("checkbox", {name: /Técnico de prueba/});
    fireEvent.change(within(form).getByLabelText(/Nombre del ámbito/), {target: {value: "Feria siguiente"}});
    fireEvent.change(within(form).getByLabelText(/Nombre del evento/), {target: {value: "Nuevo evento"}});
    fireEvent.click(staff);
    fireEvent.submit(form);
    await screen.findByText(/Ámbito «Feria siguiente» creado/);
    const [, request] = fetcher.mock.calls.find(([path]) => path.endsWith("/7/successor"));
    expect(JSON.parse(request.body)).toEqual({
      name: "Feria siguiente", event_name: "Nuevo evento", revision: "reviewed-closed", user_ids: [8],
    });
    expect([...scope.options].map(option => option.value)).toContain("9");
    expect([...document.querySelector("#changes-scope").options].map(option => option.value)).toContain("9");
  });

  it("mounts guest chat and cancels a pending login on returning to guests", async () => {
    let resolve;
    const pending = new Promise((r) => {
      resolve = r;
    });
    const fetcher = mockFetch(client, (p) =>
      p === "/auth/login" ? pending : undefined,
    );
    render(<App fetcher={fetcher} />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Iniciar sesión · Equipo" }),
    );
    fireEvent.change(screen.getByLabelText("Correo electrónico"), {
      target: { value: client.email },
    });
    fireEvent.change(screen.getByLabelText("Contraseña", { exact: true }), {
      target: { value: "synthetic-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(screen.getByLabelText("Contraseña", { exact: true })).toHaveValue(
      "",
    );
    fireEvent.click(screen.getByRole("button", { name: /Volver al chat/ }));
    await act(async () =>
      resolve(response({ access_token: "late", refresh_token: "late" })),
    );
    expect(
      await screen.findByRole("button", { name: "Iniciar sesión · Equipo" }),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", { name: "Cerrar sesión" }),
    ).not.toBeInTheDocument();
  });
  it("keeps tokens in memory, sends chat without browser history and clears all panels on logout", async () => {
    localStorage.setItem("netbot_tokens", "old");
    const fetcher = mockFetch();
    await login(fetcher);
    await waitFor(() =>
      expect(document.querySelector("#chat-send")).not.toBeDisabled(),
    );
    expect(localStorage.getItem("netbot_tokens")).toBeNull();
    fireEvent.change(document.querySelector("#chat-message"), {
      target: { value: "Consulta de prueba" },
    });
    fireEvent.submit(document.querySelector("#chat-form"));
    await screen.findByText("Respuesta segura");
    const request = fetcher.mock.calls.find(
      ([p]) => p === "/api/v1/chat/messages",
    );
    expect(JSON.parse(request[1].body)).toEqual({
      message: "Consulta de prueba",
      conversation_id: 4,
      version: 0,
    });
    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    expect(screen.queryByText("Respuesta segura")).not.toBeInTheDocument();
    expect(localStorage.length).toBe(0);
  });
  it("renders Supervisor metrics and Tickets without management controls, including direct hashes", async () => {
    history.replaceState(null, "", "#tickets-panel");
    await login(mockFetch(supervisor), supervisor);
    expect(
      screen.getByRole("heading", { name: "Tickets autorizados" }),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", { name: "Crear ticket técnico" }),
    ).not.toBeInTheDocument();
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Navegación principal" })).getByRole("link", {
        name: "Monitoreo",
      }),
    );
    await screen.findByText("firewall-demo");
    expect(screen.getByText("12 %")).toBeVisible();
    expect(
      screen.queryByRole("link", { name: "Usuarios" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(/DEMOSTRACIÓN/)).toBeVisible();
  });
  it("mounts every administrator panel and keeps native navigation across back/forward", async () => {
    await login(mockFetch(admin), admin);
    const navigation = screen.getByRole("navigation", { name: "Navegación principal" });
    for (const label of ["Chat", "Cambios de red", "Carga CSV y Excel", "Tickets", "Mi red", "Usuarios", "Mi cuenta"]) {
      const link = within(navigation).getByRole("link", {name: label});
      fireEvent.click(link);
      expect(link).toHaveAttribute("aria-current", "page");
    }
    expect(within(navigation).queryByRole("link", {name: "Dispositivos"})).toBeNull();
    fireEvent.click(within(navigation).getByRole("link", {name: "Monitoreo"}));
    const monitoring = screen.getByRole("navigation", {name: "Vistas de monitoreo"});
    for (const label of ["Dispositivos", "Alertas", "SSID y VLAN", "Planos", "Puntos de acceso", "Interfaces", "Clientes", "Firewall", "Auditoría", "Estado del sistema"]) {
      const link = within(monitoring).getByRole("link", {name: new RegExp("^" + label)});
      fireEvent.click(link);
      expect(link).toHaveAttribute("aria-current", "page");
    }
    await act(async () => {
      history.replaceState(null, "", "#devices");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(within(monitoring).getByRole("link", {name: "Dispositivos"})).toHaveAttribute("aria-current", "page");
    fireEvent.click(within(navigation).getByRole("link", {name: "Carga CSV y Excel"}));
    expect(screen.getByLabelText(/Cargar CSV de reservas/)).toBeVisible();
    expect(screen.queryByRole("button", {name: "Preparar reinicio"})).toBeNull();
    expect(document.querySelectorAll("#ssid-form")).toHaveLength(1);
    fireEvent.click(
      within(navigation).getByRole("link", { name: "Cambios de red" }),
    );
    expect(document.querySelector("#reservations-summary")).toBeVisible();
    expect(document.querySelector("#user-password")).toHaveAttribute(
      "autocomplete",
      "new-password",
    );
  });
  it("clears revealed Wi-Fi when leaving My network and rejects late responses", async () => {
    let resolve;
    const access = new Promise((r) => {
      resolve = r;
    });
    const fetcher = mockFetch(client, (p) =>
      p === "/api/v1/networks/7/access" ? access : undefined,
    );
    await login(fetcher);
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Navegación principal" })).getByRole("link", {
        name: "Mi red",
      }),
    );
    await waitFor(() =>
      expect(document.querySelector("#support-network").options.length).toBe(2),
    );
    fireEvent.change(document.querySelector("#support-network"), {
      target: { value: "7" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ver acceso Wi-Fi" }));
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Navegación principal" })).getByRole("link", {
        name: "Chat",
      }),
    );
    await act(async () =>
      resolve(
        response({
          ssid: "Feria",
          password: "DO-NOT-DISPLAY",
          expires_in: 60,
          qr_data_url: "data:image/png;base64,AA==",
        }),
      ),
    );
    expect(screen.queryByText("DO-NOT-DISPLAY")).not.toBeInTheDocument();
  });
  it("expires on a protected 401 without retrying or refreshing", async () => {
    const fetcher = mockFetch(client, (p) =>
      p === "/api/v1/chat/messages"
        ? response({ detail: "expired" }, 401)
        : undefined,
    );
    await login(fetcher);
    await waitFor(() =>
      expect(document.querySelector("#chat-send")).not.toBeDisabled(),
    );
    fireEvent.change(document.querySelector("#chat-message"), {
      target: { value: "Hola" },
    });
    fireEvent.submit(document.querySelector("#chat-form"));
    await screen.findByRole("heading", { name: "Iniciar sesión" });
    expect(
      fetcher.mock.calls.filter(([p]) => p === "/api/v1/chat/messages"),
    ).toHaveLength(1);
    expect(fetcher.mock.calls.some(([p]) => p === "/auth/refresh")).toBe(false);
  });
  it("keeps technician deep links scoped and never requests global metrics", async () => {
    const technician = {
      ...client,
      roles: ["tecnico"],
      permissions: [
        ...client.permissions,
        "networks:read:details",
        "changes:request",
        "changes:approve",
        "changes:execute",
        "tickets:read:assigned",
        "tickets:manage:assigned",
      ],
    };
    history.replaceState(null, "", "#users");
    const fetcher = mockFetch(technician);
    await login(fetcher, technician);
    await waitFor(()=>expect(location.hash).toBe("#chat"));
    const navigation = screen.getByRole("navigation", {name: "Navegación principal"});
    fireEvent.click(within(navigation).getByRole("link", {name: "Monitoreo"}));
    expect(within(screen.getByRole("navigation", {name: "Vistas de monitoreo"}))
      .getByRole("link", {name: "Puntos de acceso"})).toBeVisible();
    expect(
      screen.queryByRole("link", { name: "Usuarios" }),
    ).not.toBeInTheDocument();
    expect(
      fetcher.mock.calls.some(([p]) => p.startsWith("/api/v1/monitoring/")),
    ).toBe(false);
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Navegación principal" })).getByRole("link", {
        name: "Cambios de red",
      }),
    );
    expect(document.querySelector("#reservations-summary")).not.toBeVisible();
  });
});

it("creates a fair in Plans and exposes its published scope in CSV and Excel", async () => {
  history.replaceState(null, "", "#coverage");
  const base = "/api/v1/changes/fair-layouts";
  const binding = { id: "network-test", name: "Expositores", tag: 20, parent_interface: "igc1" };
  const fair = { id: 12, name: "Feria de prueba", site_id: "site-test" };
  const fetcher = mockFetch(admin, (path, options) => {
    if (path === base) return options.method === "POST" ? response(fair, 201) : response([]);
    if (path === base + "/sites") return response([{ id: "site-test", name: "Recinto" }]);
    if (path === base + "/12/options") return response({
      aps: [{ id: "ap-test", name: "AP Hall" }],
      networks: [binding],
      security_profiles: ["lab"],
      users: [{ id: 40, name: "Operadora" }],
    });
    if (path === base + "/12/publish") return response({ id: 19, name: fair.name }, 201);
  });
  await login(fetcher, admin);
  expect(screen.getByText("Crear o elegir feria")).toHaveAttribute("aria-current", "step");
  const create = screen.getByText("Nueva feria").closest("details");
  await act(async () => { create.open = true; });
  await screen.findByRole("option", { name: "Recinto" });
  fireEvent.change(screen.getByLabelText("Nombre de la feria (obligatorio)"), {
    target: { value: fair.name },
  });
  fireEvent.click(screen.getByRole("button", { name: "Crear feria" }));
  await screen.findByText(/Carga un plano, selecciona un AP/);
  expect(screen.getByText("Cargar planos y ubicar AP")).toHaveAttribute("aria-current", "step");

  expect(screen.getByLabelText("Nombre del plano")).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "Revisar recursos para CSV y Excel" }));
  for (const name of ["AP Hall", /Expositores .* VLAN 20/, "lab", "Operadora"]) {
    fireEvent.click(await screen.findByRole("checkbox", { name }));
  }
  fireEvent.click(screen.getByRole("button", { name: "Habilitar carga para la feria" }));
  await screen.findByText("Feria habilitada en Carga CSV y Excel.");
  expect(screen.getByRole("link", { name: "Ir a Carga CSV y Excel" })).toHaveFocus();
  const publish = fetcher.mock.calls.find(([path]) => path === base + "/12/publish")[1];
  expect(JSON.parse(publish.body)).toEqual({
    ap_ids: ["ap-test"],
    networks: [{ id: "network-test", tag: 20, parent_interface: "igc1" }],
    security_profiles: ["lab"],
    user_ids: [40],
  });

  fireEvent.click(screen.getByRole("link", { name: "Ir a Carga CSV y Excel" }));
  expect(screen.getByRole("combobox", { name: "Ámbito autorizado" })).toHaveValue("19");
});

it("opens Resumen after login from the root for a monitoring user", async () => {
  history.replaceState(null, "", location.pathname + location.search);
  await login(mockFetch(admin), admin);
  expect(location.hash).toBe("#overview");
  expect(screen.getByRole("link", { name: "Resumen" })).toHaveAttribute("aria-current", "page");
});


it("guides an admin from the empty scope selector to Plans and explains missing site configuration", async () => {
  history.replaceState(null, "", "#csv");
  const base = "/api/v1/changes/fair-layouts";
  await login(mockFetch(admin, (path) => {
    if (path === base) return response([{ id: 12, name: "Feria de prueba" }]);
    if (path === base + "/12/options") return response({ detail: "Configura MONITORING_SITE_ID." }, 503);
  }), admin);
  const setup = await screen.findByRole("link", { name: "Configurar una feria en Planos" });
  expect(setup).toHaveAttribute("href", "#coverage");
  await act(async () => {
    history.replaceState(null, "", setup.hash);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
  fireEvent.change(screen.getByLabelText("Feria", { exact: true }), { target: { value: "12" } });
  const access = screen.getByText("3. Habilitar Carga CSV y Excel").closest("details");
  await act(async () => { access.open = true; });
  expect(await screen.findByText(/La feria está guardada.*vincular el sitio OPNsense/)).toBeVisible();
});

it("confirms a fair from chat before sending the create request and opens its plans", async () => {
  history.replaceState(null, "", "#chat");
  const base = "/api/v1/changes/fair-layouts";
  const saved = [];
  const fetcher = mockFetch(admin, (path, options) => {
    if (path === "/api/v1/chat/messages") {
      return response({ answer: "Revisa las propuestas.", version: 1, fair_proposals: [1, 2].map(index => ({
        action: "create", name: `Feria ${index}`, site_id: "site-test", site_name: "Recinto",
      })) });
    }
    if (path === base && options.method === "POST") {
      const fair = { id: 12, ...JSON.parse(options.body) };
      saved.push(fair);
      return response(fair, 201);
    }
    if (path === base) return response([...saved]);
  });
  await login(fetcher, admin);
  await waitFor(() => expect(document.querySelector("#chat-send")).not.toBeDisabled());
  fireEvent.change(document.querySelector("#chat-message"), { target: { value: "Crea Feria 1 y Feria 2" } });
  fireEvent.submit(document.querySelector("#chat-form"));
  const cards = await screen.findAllByRole("button", { name: "Crear feria", exact: true });
  expect(cards).toHaveLength(2);
  expect(saved).toEqual([]);
  fireEvent.click(cards[0]);
  await screen.findByText(/Feria guardada/);
  expect(saved).toEqual([{ id: 12, name: "Feria 1", site_id: "site-test" }]);
  fireEvent.click(screen.getByRole("button", { name: "Abrir feria en Planos" }));
  await waitFor(() => expect(screen.getByLabelText("Feria", { exact: true })).toHaveValue("12"));
});

it("moves decided plans out of manual changes and keeps them in the change log", async () => {
  history.replaceState(null, "", "#provisioning");
  const base = "/api/v1/changes";
  const plan = (id, status) => ({
    id, status, rows: [], expires_at: new Date(Date.now() + 60_000).toISOString(),
  });
  let pending = plan("pending", "preview");
  await login(mockFetch(admin, (path, options) => {
    if (path === base + "/ssid-plans") return response([
      pending, plan("old", "cancelled"), plan("stale", "expired"),
      plan("approved", "confirmed"), plan("done", "completed"), plan("next", "preview"),
    ]);
    if (path === base + "/ssid-vlan-change-plans") return response([
      { ...plan("vlan-queued", "confirmed"), ssid: "Invitados" },
      { ...plan("vlan-preview", "preview"), ssid: "Staff" },
    ]);
    if (path === base + "/device-restart-plans") return response([
      { ...plan("reboot", "completed"), device_name: "AP de laboratorio" },
    ]);
    if (path === base + "/ssid-plans/pending/cancel" && options.method === "POST") {
      pending = { ...pending, status: "cancelled" };
      return response(pending);
    }
  }), admin);
  const pendingCard = await screen.findByRole("article", { name: "Plan pending · preview" });
  for (const historical of ["old · cancelled", "stale · expired", "approved · confirmed", "done · completed"]) {
    expect(screen.queryByRole("article", { name: `Plan ${historical}` })).toBeNull();
  }
  expect(await screen.findByText(/Cambio de VLAN · «Staff»/)).toBeVisible();
  expect(screen.queryByText(/Cambio de VLAN · «Invitados»/)).not.toBeVisible();
  expect(screen.queryByText(/Reinicio · AP de laboratorio/)).not.toBeVisible();
  fireEvent.click(within(pendingCard).getByRole("button", { name: "Cancelar propuesta" }));
  await waitFor(() => expect(screen.queryByRole("article", { name: "Plan pending · preview" })).toBeNull());
  const link = screen.getByRole("link", { name: "Abrir registro de cambios" });
  expect(link).toHaveFocus();
  await act(async () => {
    history.replaceState(null, "", link.hash);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
  for (const historical of ["pending · cancelled", "old · cancelled", "stale · expired", "approved · confirmed", "done · completed"]) {
    expect(await screen.findByRole("article", { name: `Plan ${historical}` })).toBeVisible();
  }
  expect(screen.queryByRole("article", { name: "Plan next · preview" })).toBeNull();
  expect(screen.getByText(/Cambio de VLAN · «Invitados»/)).toBeVisible();
  expect(screen.getByText(/Reinicio · AP de laboratorio/)).toBeVisible();
  expect(screen.queryByText(/Cambio de VLAN · «Staff»/)).not.toBeVisible();
  expect(document.querySelector("#ssid-form")).not.toBeVisible();
});

it("prepares and confirms an individual QR delivery without keeping the password in the form", async () => {
  history.replaceState(null, "", "#provisioning");
  const base = "/api/v1/changes";
  const endpoint = base + "/ssid-plans/delivery";
  const recipient = "recipient@example.com";
  let saved;
  const fetcher = mockFetch(admin, (path) => {
    if (path === base + "/wifi-scopes") return response([{ id: 7, name: "Feria" }]);
    if (path === base + "/wifi-scopes/7/options") return response({
      accepts_changes: true, networks: [{ id: "net-20", tag: 20, parent_interface: "igc1" }],
      aps: [{ id: "ap-one", name: "AP de prueba" }], security_profiles: ["lab"],
    });
    if (path === endpoint) {
      saved = {
        id: "qr-test", revision: "reviewed", status: "preview",
        delivery_status: "pending", delivery_recipient: recipient,
        expires_at: new Date(Date.now() + 60_000).toISOString(),
        rows: [{ row_number: 1, errors: [], proposal: { ssid: "Red prueba",
          network_id: "net-20", ap_ids: ["ap-one"], security_profile: "lab" } }],
      };
      return response(saved, 201);
    }
    if (path === base + "/ssid-plans/qr-test/confirm") {
      saved = { ...saved, status: "confirmed", selection: [1] };
      return response(saved);
    }
    if (path === base + "/ssid-plans") return response(saved ? [saved] : []);
  });
  await login(fetcher, admin);
  const scope = document.querySelector("#ssid-scope");
  await waitFor(() => expect(Array.from(scope.options).some(option => option.value === "7")).toBe(true));
  fireEvent.change(scope, { target: { value: "7" } });
  fireEvent.click(await screen.findByRole("checkbox", { name: "AP de prueba" }));
  for (const [id, value] of [
    ["ssid-profile", "lab"], ["ssid-network", "net-20"], ["ssid-name", "Red prueba"],
    ["ssid-purpose", "Prueba del adjunto"], ["ssid-delivery-passphrase", "credential-for-test"],
    ["ssid-delivery-recipient", recipient],
  ]) {
    fireEvent.change(document.getElementById(id), { target: { value } });
  }
  fireEvent.submit(document.querySelector("#ssid-form"));
  expect(await screen.findByText("Enviar QR a " + recipient)).toBeVisible();
  expect(document.querySelector("#ssid-delivery-passphrase")).toHaveValue("");
  expect(JSON.parse(fetcher.mock.calls.find(([path]) => path === endpoint)[1].body).delivery)
    .toEqual({ passphrase: "credential-for-test", recipient });
  const plan = screen.getByRole("article", { name: "Plan qr-test · preview" });
  fireEvent.click(within(plan).getByRole("checkbox"));
  fireEvent.click(within(plan).getByRole("button", {name: "Confirmar las filas seleccionadas"}));
  expect(await screen.findByText("1 fila(s) aprobadas. Consulta el Registro de cambios.")).toBeVisible();
  expect(screen.queryByRole("article", { name: "Plan qr-test · confirmed" })).toBeNull();
});

it("keeps the closure visible while refreshing and blocks confirmation after a failed review", async () => {
  history.replaceState(null, "", "#provisioning");
  const base = "/api/v1/changes/wifi-scopes";
  const snapshot = {
    event_name: "Feria de prueba", accepts_changes: true, revision: "revision-1",
    pending: [], blockers: [], review: [], linked_reservations: [],
  };
  let reviewCount = 0;
  let finishReview;
  const pending = new Promise(resolve => { finishReview = resolve; });
  const fetcher = mockFetch(admin, path => {
    if (path === base) return response([{id: 7, name: "Feria de prueba"}]);
    if (path === base + "/7/options") return response({networks: [], security_profiles: [], aps: []});
    if (path === base + "/7/closure-preview")
      return ++reviewCount === 2 ? pending : response(snapshot);
  });
  await login(fetcher, admin);
  const scope = document.querySelector("#ssid-scope");
  await waitFor(() => expect(scope.options).toHaveLength(2));
  fireEvent.change(scope, {target: {value: "7"}});
  const review = screen.getByRole("button", {name: "Revisar cierre del ámbito"});
  await waitFor(() => expect(review).toBeEnabled());
  fireEvent.click(review);
  const summary = await screen.findByRole("region", {name: "Resumen del cierre"});
  expect(summary).toHaveFocus();
  fireEvent.click(review);
  expect(summary).toBeVisible();
  expect(screen.getByRole("button", {name: "Confirmar cierre del ámbito"})).toBeDisabled();
  await act(async () => finishReview(response({detail: "Consulta indisponible."}, 503)));
  expect(summary).toBeVisible();
  expect(screen.queryByRole("button", {name: "Confirmar cierre del ámbito"})).toBeNull();
  expect(screen.getByText("Consulta indisponible. Vuelve a revisar el cierre.")).toHaveFocus();
  fireEvent.click(review);
  await waitFor(() => expect(screen.getByRole("button", {name: "Confirmar cierre del ámbito"})).toBeEnabled());
});
