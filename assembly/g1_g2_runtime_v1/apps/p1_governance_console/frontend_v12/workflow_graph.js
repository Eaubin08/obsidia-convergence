export function mountWorkflowGraphEditor({ root, workflow, capabilities, agents, apiPost, escapeHtml }) {
  let nodes = Array.isArray(workflow.graph_nodes) ? structuredClone(workflow.graph_nodes) :
    (workflow.steps || []).map((label, index) => ({
      node_id: `step_${index + 1}`,
      label,
      capability_id: "",
      agent_id: "",
      responsible: (workflow.actors || [])[0] || "",
      condition: "",
      inputs: "",
      outputs: "",
    }));
  let edges = Array.isArray(workflow.graph_edges) ? structuredClone(workflow.graph_edges) :
    nodes.slice(1).map((node, index) => ({ edge_id: `edge_${index + 1}`, source: nodes[index].node_id, target: node.node_id, condition: "" }));

  const option = (items, value, label) => items.map((item) => {
    const id = item.id || item;
    const text = label ? label(item) : item;
    return `<option value="${escapeHtml(id)}" ${id === value ? "selected" : ""}>${escapeHtml(text)}</option>`;
  }).join("");

  const render = () => {
    const nodeOptions = option(nodes, "", (node) => node.label || node.node_id);
    root.innerHTML = `
      <section class="v12-card" aria-label="Workflow graph candidate editor">
        <h3>Workflow steps and connections</h3>
        <p class="muted">Changes are saved as a candidate graph. Saving does not execute applications or grant authority.</p>
        <div class="v12-grid-3">
          <label>Step name<input id="graph-new-label" placeholder="Describe a workflow step" /></label>
          <label>Discovered API or MCP capability<select id="graph-new-capability"><option value="">No external capability</option>${option(capabilities, "")}</select></label>
          <label>Assign agent<select id="graph-new-agent"><option value="">No agent assigned</option>${option(agents, "", (agent) => agent.name)}</select></label>
        </div>
        <button id="graph-add-node" class="btn-secondary">Add step</button>
        <div id="graph-node-list" style="display:grid;gap:10px;margin-top:12px;"></div>
        <div class="v12-card" style="margin-top:12px;">
          <h4>Connections between steps</h4>
          <div class="v12-grid-3">
            <label>From<select id="graph-edge-source">${nodeOptions}</select></label>
            <label>To<select id="graph-edge-target">${nodeOptions}</select></label>
            <label>Connection condition<input id="graph-edge-condition" placeholder="Optional condition" /></label>
          </div>
          <button id="graph-add-edge" class="btn-secondary">Connect steps</button>
          <div id="graph-edge-list" style="display:grid;gap:6px;margin-top:8px;"></div>
        </div>
        <div style="display:flex;gap:8px;align-items:center;margin-top:12px;">
          <button id="graph-save" class="btn-primary">Save candidate graph</button>
          <span id="graph-save-status" class="muted" role="status"></span>
        </div>
      </section>`;

    const nodeList = root.querySelector("#graph-node-list");
    nodeList.innerHTML = nodes.map((node, index) => `
      <article class="verdict-col" data-node-card="${escapeHtml(node.node_id)}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <strong>Step ${index + 1}</strong>
          <button type="button" class="btn-ghost" data-remove-node="${escapeHtml(node.node_id)}">Remove</button>
        </div>
        <div class="v12-grid-2">
          <label>Step name<input data-node-field="label" data-node-id="${escapeHtml(node.node_id)}" value="${escapeHtml(node.label || "")}" /></label>
          <label>Capability<select data-node-field="capability_id" data-node-id="${escapeHtml(node.node_id)}"><option value="">No external capability</option>${option(capabilities, node.capability_id || "")}</select></label>
          <label>Assigned agent<select data-node-field="agent_id" data-node-id="${escapeHtml(node.node_id)}"><option value="">No agent assigned</option>${option(agents, node.agent_id || "", (agent) => agent.name)}</select></label>
          <label>Responsible person or role<input data-node-field="responsible" data-node-id="${escapeHtml(node.node_id)}" value="${escapeHtml(node.responsible || "")}" /></label>
          <label>Condition<input data-node-field="condition" data-node-id="${escapeHtml(node.node_id)}" value="${escapeHtml(node.condition || "")}" placeholder="Run when..." /></label>
          <label>Inputs<input data-node-field="inputs" data-node-id="${escapeHtml(node.node_id)}" value="${escapeHtml(node.inputs || "")}" placeholder="Information this step needs" /></label>
          <label>Outputs<input data-node-field="outputs" data-node-id="${escapeHtml(node.node_id)}" value="${escapeHtml(node.outputs || "")}" placeholder="Information this step produces" /></label>
        </div>
      </article>`).join("") || '<p class="muted">No steps yet. Add a step above.</p>';

    root.querySelector("#graph-edge-list").innerHTML = edges.map((edge) => {
      const source = nodes.find((node) => node.node_id === edge.source)?.label || edge.source;
      const target = nodes.find((node) => node.node_id === edge.target)?.label || edge.target;
      return `<div class="verdict-col" style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <span>${escapeHtml(source)} → ${escapeHtml(target)}${edge.condition ? ` · when ${escapeHtml(edge.condition)}` : ""}</span>
        <button type="button" class="btn-ghost" data-remove-edge="${escapeHtml(edge.edge_id)}">Remove connection</button>
      </div>`;
    }).join("") || '<p class="muted">No connections defined.</p>';

    root.querySelector("#graph-add-node").onclick = () => {
      const label = root.querySelector("#graph-new-label").value.trim();
      if (!label) { root.querySelector("#graph-save-status").textContent = "Enter a step name first."; return; }
      const previous = nodes.at(-1);
      const node = {
        node_id: `step_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`,
        label,
        capability_id: root.querySelector("#graph-new-capability").value,
        agent_id: root.querySelector("#graph-new-agent").value,
        responsible: "",
        condition: "",
        inputs: "",
        outputs: "",
      };
      nodes.push(node);
      if (previous) edges.push({ edge_id: `edge_${node.node_id}`, source: previous.node_id, target: node.node_id, condition: "" });
      render();
    };
    root.querySelector("#graph-add-edge").onclick = () => {
      const source = root.querySelector("#graph-edge-source").value;
      const target = root.querySelector("#graph-edge-target").value;
      const condition = root.querySelector("#graph-edge-condition").value.trim();
      if (!source || !target || source === target || edges.some((edge) => edge.source === source && edge.target === target)) {
        root.querySelector("#graph-save-status").textContent = "Choose two distinct steps; duplicate connections are not added.";
        return;
      }
      edges.push({ edge_id: `edge_${Date.now().toString(36)}`, source, target, condition });
      render();
    };
    root.querySelectorAll("[data-remove-node]").forEach((button) => {
      button.onclick = () => {
        const id = button.dataset.removeNode;
        nodes = nodes.filter((node) => node.node_id !== id);
        edges = edges.filter((edge) => edge.source !== id && edge.target !== id);
        render();
      };
    });
    root.querySelectorAll("[data-remove-edge]").forEach((button) => {
      button.onclick = () => { edges = edges.filter((edge) => edge.edge_id !== button.dataset.removeEdge); render(); };
    });
    root.querySelectorAll("[data-node-field]").forEach((field) => {
      const update = () => {
        const node = nodes.find((item) => item.node_id === field.dataset.nodeId);
        if (node) node[field.dataset.nodeField] = field.value;
      };
      field.addEventListener("input", update);
      field.addEventListener("change", update);
    });
    root.querySelector("#graph-save").onclick = async () => {
      const status = root.querySelector("#graph-save-status");
      const emptyLabel = nodes.find((node) => !String(node.label || "").trim());
      if (emptyLabel) { status.textContent = "Every step needs a name before saving."; return; }
      const result = await apiPost(`/api/v13/nova/workflows/${encodeURIComponent(workflow.id)}`, {
        graph_nodes: nodes,
        graph_edges: edges,
      });
      status.textContent = result.ok ? "Candidate graph saved. External actions remain separately governed." : (result.data?.detail?.reason || "Candidate graph was not saved.");
    };
  };

  render();
}
