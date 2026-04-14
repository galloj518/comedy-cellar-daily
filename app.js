const today = new Date("2026-04-12T09:00:00-04:00");

const invoices = [
  {
    id: "INV-4021",
    client: "North Star Studio",
    email: "ap@northstarstudio.co",
    amount: 4200,
    dueDate: "2026-03-26",
    lastFollowUp: "2026-04-05",
    status: "overdue",
    note: "Website redesign final milestone. Client usually pays after a reminder.",
  },
  {
    id: "INV-4027",
    client: "Harbor Lane Dental",
    email: "office@harborlanedental.com",
    amount: 1850,
    dueDate: "2026-04-11",
    lastFollowUp: "2026-04-08",
    status: "due",
    note: "Monthly ads management retainer. Good client, low collection risk.",
  },
  {
    id: "INV-4030",
    client: "BrightPeak Electric",
    email: "billing@brightpeakelectric.com",
    amount: 6900,
    dueDate: "2026-03-19",
    lastFollowUp: "2026-03-29",
    status: "overdue",
    note: "Large install deposit balance. High-value follow-up candidate.",
  },
  {
    id: "INV-4033",
    client: "Marlow Copy Lab",
    email: "finance@marlowcopylab.com",
    amount: 980,
    dueDate: "2026-04-15",
    lastFollowUp: null,
    status: "open",
    note: "Copywriting sprint. Not late yet, but due this week.",
  },
  {
    id: "INV-4038",
    client: "Oakwell Fitness",
    email: "bookkeeping@oakwellfit.com",
    amount: 2550,
    dueDate: "2026-04-02",
    lastFollowUp: "2026-04-09",
    status: "overdue",
    note: "Branding package. Friendly owner, but accounts payable is slow.",
  },
  {
    id: "INV-4040",
    client: "Summit Legal Group",
    email: "accounts@summitlegalgroup.com",
    amount: 3200,
    dueDate: "2026-04-13",
    lastFollowUp: null,
    status: "open",
    note: "Landing page project. Due tomorrow.",
  },
];

const filterSelect = document.querySelector("#filter-select");
const toneSelect = document.querySelector("#tone-select");
const invoiceList = document.querySelector("#invoice-list");
const invoiceTemplate = document.querySelector("#invoice-template");

let activeInvoiceId = invoices[0].id;

function init() {
  fillStats();
  renderInvoices();
  renderSummary();
  renderDraft(getActiveInvoice());

  filterSelect.addEventListener("change", () => {
    const visible = getVisibleInvoices();
    if (!visible.some((invoice) => invoice.id === activeInvoiceId)) {
      activeInvoiceId = visible[0]?.id ?? invoices[0].id;
    }
    renderInvoices();
    renderSummary();
    renderDraft(getActiveInvoice());
  });

  toneSelect.addEventListener("change", () => {
    renderDraft(getActiveInvoice());
  });
}

function decorateInvoice(invoice) {
  const dueDate = new Date(`${invoice.dueDate}T09:00:00-04:00`);
  const lastFollowUp = invoice.lastFollowUp
    ? new Date(`${invoice.lastFollowUp}T09:00:00-04:00`)
    : null;
  const daysLate = Math.max(0, Math.floor((today - dueDate) / 86400000));
  const daysSinceFollowUp = lastFollowUp ? Math.floor((today - lastFollowUp) / 86400000) : 99;
  const needsFollowUpToday = daysLate > 0 && daysSinceFollowUp >= 4;
  const urgency = Math.round(invoice.amount / 120 + daysLate * 4 + (needsFollowUpToday ? 22 : 0));

  return {
    ...invoice,
    dueDateObj: dueDate,
    daysLate,
    daysSinceFollowUp,
    needsFollowUpToday,
    urgency,
  };
}

function getVisibleInvoices() {
  const decorated = invoices.map(decorateInvoice);
  const filter = filterSelect.value;

  let filtered = decorated;
  if (filter === "due") {
    filtered = decorated.filter((invoice) => invoice.daysLate === 0 && daysUntil(invoice.dueDateObj) <= 3);
  } else if (filter === "overdue") {
    filtered = decorated.filter((invoice) => invoice.daysLate > 0);
  } else if (filter === "today") {
    filtered = decorated.filter((invoice) => invoice.needsFollowUpToday);
  }

  return filtered.sort((a, b) => b.urgency - a.urgency);
}

function getActiveInvoice() {
  return getVisibleInvoices().find((invoice) => invoice.id === activeInvoiceId) ?? getVisibleInvoices()[0];
}

function fillStats() {
  const decorated = invoices.map(decorateInvoice);
  const cashRisk = decorated.filter((invoice) => invoice.daysLate > 0).reduce((sum, invoice) => sum + invoice.amount, 0);
  const overdue = decorated.filter((invoice) => invoice.daysLate > 0).length;
  const followUps = decorated.filter((invoice) => invoice.needsFollowUpToday).length;

  document.querySelector("#cash-risk").textContent = formatCurrency(cashRisk);
  document.querySelector("#overdue-count").textContent = overdue;
  document.querySelector("#followup-count").textContent = followUps;
}

function renderSummary() {
  const visible = getVisibleInvoices();
  const overdue = visible.filter((invoice) => invoice.daysLate > 0);
  const topPriority = visible[0];
  const largestOverdue = overdue.sort((a, b) => b.amount - a.amount)[0];
  const averageLate = overdue.length
    ? `${Math.round(overdue.reduce((sum, invoice) => sum + invoice.daysLate, 0) / overdue.length)} days`
    : "0 days";

  document.querySelector("#top-priority").textContent = topPriority
    ? `${topPriority.client} (${formatCurrency(topPriority.amount)})`
    : "--";
  document.querySelector("#largest-overdue").textContent = largestOverdue
    ? `${largestOverdue.client} (${formatCurrency(largestOverdue.amount)})`
    : "--";
  document.querySelector("#average-late").textContent = averageLate;
  document.querySelector("#invoice-count").textContent = `${visible.length} records`;
}

function renderInvoices() {
  const visible = getVisibleInvoices();
  invoiceList.innerHTML = "";

  for (const invoice of visible) {
    const node = invoiceTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector(".invoice-client").textContent = invoice.client;
    node.querySelector(".invoice-meta").textContent = `${invoice.id} | Due ${formatDate(invoice.dueDateObj)}`;
    node.querySelector(".invoice-amount").textContent = formatCurrency(invoice.amount);
    node.querySelector(".invoice-note").textContent = invoice.note;

    const pills = node.querySelector(".invoice-pills");
    addPill(pills, `${invoice.urgency} urgency`);
    addPill(pills, invoice.daysLate > 0 ? `${invoice.daysLate} days late` : `${daysUntil(invoice.dueDateObj)} days to due`);
    addPill(pills, invoice.needsFollowUpToday ? "Follow up today" : "Monitor", invoice.needsFollowUpToday);

    if (invoice.id === activeInvoiceId) {
      node.classList.add("is-active");
    }

    node.addEventListener("click", () => {
      activeInvoiceId = invoice.id;
      renderInvoices();
      renderDraft(invoice);
    });

    invoiceList.append(node);
  }
}

function renderDraft(invoice) {
  if (!invoice) {
    document.querySelector("#draft-subject").textContent = "No invoice selected";
    document.querySelector("#draft-body").textContent = "Adjust the filter to see available invoices.";
    return;
  }

  const tone = toneSelect.value;
  document.querySelector("#draft-subject").textContent = `Follow-up on ${invoice.id} for ${invoice.client}`;
  document.querySelector("#draft-body").textContent = buildDraft(invoice, tone);
}

function buildDraft(invoice, tone) {
  const opening = {
    warm: `Hi ${invoice.client},\n\nHope you're doing well. I wanted to check in on invoice ${invoice.id}, which was due on ${formatDate(invoice.dueDateObj)}.`,
    firm: `Hi ${invoice.client},\n\nI'm following up on invoice ${invoice.id}, which was due on ${formatDate(invoice.dueDateObj)} and is still outstanding.`,
    direct: `Hi ${invoice.client},\n\nInvoice ${invoice.id} for ${formatCurrency(invoice.amount)} is still unpaid after the ${formatDate(invoice.dueDateObj)} due date.`,
  }[tone];

  const middle = invoice.daysLate > 0
    ? `The current outstanding balance is ${formatCurrency(invoice.amount)}, and it is now ${invoice.daysLate} day${invoice.daysLate === 1 ? "" : "s"} late.`
    : `The current outstanding balance is ${formatCurrency(invoice.amount)} and the due date is approaching.`;

  const close = {
    warm: "If payment is already in motion, no problem at all. If not, could you let me know when I should expect it?\n\nThank you,\n[Your Name]",
    firm: "Please let me know the expected payment date today so I can update my records.\n\nBest,\n[Your Name]",
    direct: "Please confirm payment timing today. If helpful, I can resend the invoice immediately.\n\n[Your Name]",
  }[tone];

  return `${opening}\n\n${middle}\n\n${close}`;
}

function addPill(container, text, danger = false) {
  const pill = document.createElement("span");
  pill.className = danger ? "pill pill-danger" : "pill";
  pill.textContent = text;
  container.append(pill);
}

function formatCurrency(value) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}

function formatDate(date) {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function daysUntil(date) {
  return Math.max(0, Math.ceil((date - today) / 86400000));
}

init();
