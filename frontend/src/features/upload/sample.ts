// Synthetic English reports served from public/, so visitors without a report of their own can try
// the upload in one click. Each is a report of samples/ (see sample.test.ts); `lab` is its profile.
export const SAMPLES = [
  { label: "Pendulum", url: "/samples/demo-pendulum.docx", name: "demo-pendulum.docx", lab: "pendulum" },
  { label: "Projectile · General lab", url: "/samples/demo-projectile.docx", name: "demo-projectile.docx", lab: "general" },
  { label: "Ohm's law · Clean", url: "/samples/demo-ohms-clean.docx", name: "demo-ohms-clean.docx", lab: "ohms_law" },
] as const;

export type Sample = (typeof SAMPLES)[number];
