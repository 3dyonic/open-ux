// Real catalog text. scripts/check-landing.js fails when it drifts from catalog/.

export const REQUESTS = [
  {
    id: "delete",
    ask: "Add a delete button",
    container: "actions_and_decisions",
    card: "protect_destructive_and_leave",
    rules: [
      {
        id: "ant.prefer-undo-or-popconfirm-over-modal",
        text: "Prefer Undo or Popconfirm for delete; avoid Modal double-confirm when undo works.",
        source: "Ant Design",
      },
      {
        id: "mui.avoid-apologies-alarm-ambiguity-in-dialog-titles",
        text: "Dialog titles avoid apologies, alarm, and vague “Are you sure?” wording.",
        source: "MUI",
      },
    ],
    reason: {
      id: "loss",
      title: "Loss aversion",
      text: "In decisions, a loss tends to weigh more than an equal gain.",
      source: "Arioli et al. (2026)",
      url: "https://doi.org/10.3389/fpsyg.2026.1777535",
    },
    judgment: "Can this delete really be undone here, and for how long?",
  },
  {
    id: "signup",
    ask: "Lay out a sign-up form",
    container: "forms_and_input",
    card: "design_a_form",
    rules: [
      {
        id: "uswds.forms-simple-vertical-stack",
        text: "Forms stay a simple vertical stack that matches HTML source order for assistive tech.",
        source: "USWDS",
      },
      {
        id: "ant.no-multi-column-form-in-one-area",
        text: "One form area stays a single reading column; long forms use titled cards.",
        source: "Ant Design",
      },
    ],
    reason: {
      id: "gestalt_grouping",
      title: "Gestalt: proximity and similarity",
      text: "Things that are close together, or look alike, tend to be seen as belonging together.",
      source: "Schneider and Mattes (2022)",
      url: "https://doi.org/10.3758/s13423-021-01949-2",
    },
    judgment: "Which of these fields belong together in this product?",
  },
  {
    id: "soldout",
    ask: "Show a sold-out size",
    container: "actions_and_decisions",
    card: "design_actions_and_ctas",
    rules: [],
    reason: {
      id: "gulf_of_execution",
      title: "Gulf of execution",
      text: "A gap opens when the system does not offer the action people want, or makes it hard to do.",
      source: "Kaaronen (2017)",
      url: "https://doi.org/10.3389/fpsyg.2017.01974",
    },
    judgment: "Block the size, or let people ask for it? The shop has to say.",
  },
];

export const JOBS = [
  { id: "forms_and_input", title: "Forms & input", count: 83, cards: ["Design a form", "Handle form errors", "Compose sign-in"] },
  { id: "actions_and_decisions", title: "Actions & decisions", count: 40, cards: ["Design actions and CTAs", "Protect destructive and leave"] },
  { id: "feedback_and_status", title: "Feedback & status", count: 29, cards: ["Compose feedback"] },
  { id: "layout_and_data_display", title: "Layout & data display", count: 23, cards: ["Compose a data display", "Compose the layout", "Write the interface"] },
  { id: "navigation_and_wayfinding", title: "Navigation & wayfinding", count: 15, cards: ["Orient in the place", "Compose search"] },
  { id: "overlays_and_content_structure", title: "Overlays & content structure", count: 10, cards: ["Choose an overlay"] },
  { id: "multi_step_flows", title: "Multi-step flows", count: 4, cards: ["Build a multi-step flow"] },
];

export const CARD_TITLES = {
  protect_destructive_and_leave: "Protect destructive and leave",
  design_a_form: "Design a form",
  design_actions_and_ctas: "Design actions and CTAs",
};
