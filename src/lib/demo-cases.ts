export const DEMO_STAGES = {
  recovered: "Recovered",
  handover: "Handover scheduled",
  review: "Campus review",
  verify: "Ownership questions",
  monitoring: "Monitoring",
  closed: "Match closed",
} as const;

export type DemoStage = keyof typeof DEMO_STAGES;

interface DemoCase {
  id: string;
  name: string;
  category: string;
  location: string;
  stage: DemoStage;
  lost: string;
  found?: string;
  clue: string;
  outcome: string;
}

export const DEMO_CASES: DemoCase[] = [
  {
    id: "library-wallet", name: "Brown library wallet", category: "Wallets", location: "Library reading room", stage: "recovered",
    lost: "A brown leather wallet went missing after an afternoon study session.",
    found: "A brown leather wallet was handed to the library help desk the same day.",
    clue: "The description, building, and short time gap supported the match. The finder’s private evidence was reviewed by staff.",
    outcome: "The owner collected the wallet at the help desk. Campus staff and the owner each confirmed the handover.",
  },
  {
    id: "lab-headphones", name: "Lab headphones", category: "Electronics", location: "Robotics lab", stage: "recovered",
    lost: "Wireless headphones in a navy case went missing after a robotics session.",
    found: "A navy headphone case was found under a lab workbench before closing.",
    clue: "The case color and lab location aligned. Staff verified a detail inside the case.",
    outcome: "The lab supervisor released the headphones after the owner arrived. Both confirmations closed the case.",
  },
  {
    id: "recreation-keys", name: "Recreation center keys", category: "Keys", location: "Recreation center", stage: "recovered",
    lost: "A small set of keys went missing near the indoor courts.",
    found: "A key ring was handed to recreation staff after the final booking.",
    clue: "The time and venue aligned, and the owner described the unusual arrangement of keys.",
    outcome: "The recreation desk confirmed release, then the owner confirmed receipt.",
  },
  {
    id: "design-sketchbook", name: "Studio sketchbook", category: "Books", location: "Design studio", stage: "recovered",
    lost: "A charcoal sketchbook went missing after the open studio.",
    found: "A matching unmarked book was found in the studio storage area.",
    clue: "The owner supplied a detail from an interior page, which staff checked against the recovered book.",
    outcome: "Both parties confirmed the handover at studio reception.",
  },
  {
    id: "union-bottle", name: "Steel water bottle", category: "Accessories", location: "Student union", stage: "handover",
    lost: "A tall steel bottle was left near the student union café.",
    found: "A matching steel bottle was turned in to the union desk.",
    clue: "The owner described a distinguishing mark underneath, and staff approved the case.",
    outcome: "Pickup is booked at the student union desk. Sign-off is still due from both parties.",
  },
  {
    id: "campus-id", name: "Campus identity card", category: "ID Cards", location: "Main gate", stage: "handover",
    lost: "A campus identity card went missing near the main gate.",
    found: "Gate staff received an identity card from a passerby. Its photo and identifier stay private.",
    clue: "Staff checked the owner’s evidence without publishing the card details.",
    outcome: "Pickup is scheduled at campus security. The finder receives no handover code.",
  },
  {
    id: "astronomy-tripod", name: "Compact camera tripod", category: "Accessories", location: "Observatory", stage: "handover",
    lost: "A compact tripod went missing after a campus astronomy event.",
    found: "Event staff received a folded tripod with a padded bag.",
    clue: "The bags and location matched, and a private accessory detail supported staff approval.",
    outcome: "The appointment shows the pickup location and time. The case remains open until both confirmations arrive.",
  },
  {
    id: "lecture-calculator", name: "Scientific calculator", category: "Electronics", location: "Lecture hall", stage: "handover",
    lost: "A graphite calculator was misplaced at the front of a lecture hall.",
    found: "A calculator with a similar protective cover was turned in after class.",
    clue: "The owner described a detail on the back of the calculator and staff approved it.",
    outcome: "Pickup is arranged at the academic office. The release code is available to the owner.",
  },
  {
    id: "field-camera", name: "Compact field camera", category: "Electronics", location: "Sports pavilion", stage: "review",
    lost: "A compact silver camera went missing during a sports event.",
    found: "A silver camera was recovered near the pavilion benches.",
    clue: "The photo and timing support a match. Ownership answers are awaiting an independent review.",
    outcome: "No pickup is scheduled while campus staff review the evidence.",
  },
  {
    id: "bus-pass-case", name: "Transit pass holder", category: "ID Cards", location: "Shuttle stop", stage: "review",
    lost: "A dark transit pass holder went missing near the shuttle stop.",
    found: "A pass holder was handed to campus security. Public results omit the photo.",
    clue: "The finder supplied no private evidence, so the system sent the case directly to staff.",
    outcome: "Staff must document independent evidence before approval.",
  },
  {
    id: "music-hoodie", name: "Teal music society hoodie", category: "Clothing", location: "Music hall", stage: "review",
    lost: "A teal hoodie was misplaced after rehearsal.",
    found: "A similar hoodie was found in the music hall changing area.",
    clue: "The color and venue align. The claimant’s answer about an interior mark conflicted with finder evidence.",
    outcome: "Staff received a disputed-claim notification. No release is authorized.",
  },
  {
    id: "workshop-satchel", name: "Canvas workshop satchel", category: "Bags", location: "Makerspace", stage: "review",
    lost: "A canvas satchel went missing during a crowded workshop.",
    found: "A canvas bag with similar straps was turned into the makerspace desk.",
    clue: "The owner submitted private answers, including a description of the inside pocket.",
    outcome: "Staff can inspect the evidence. Public browse continues to show only general item details.",
  },
  {
    id: "cafeteria-watch", name: "Sports watch", category: "Accessories", location: "Cafeteria", stage: "verify",
    lost: "A gray sports watch was misplaced during lunch.",
    found: "A gray watch was recovered near the cafeteria trays.",
    clue: "The timing and location support a possible match.",
    outcome: "The owner can answer questions about hidden features. The finder’s expected answers stay private.",
  },
  {
    id: "garden-umbrella", name: "Blue folding umbrella", category: "Accessories", location: "Courtyard", stage: "verify",
    lost: "A navy folding umbrella was left at a courtyard table.",
    found: "A navy umbrella was collected after the rain.",
    clue: "The shade, folding shape and campus area support the match.",
    outcome: "Private ownership questions are ready. A matching photo alone cannot authorize pickup.",
  },
  {
    id: "computer-lab-drive", name: "Portable USB drive", category: "Electronics", location: "Computer lab", stage: "verify",
    lost: "A small metal USB drive went missing after a lab session.",
    found: "Lab staff found a silver USB drive near the shared workstations.",
    clue: "The material and short delay support a match; several similar drives exist.",
    outcome: "The owner must describe a private physical detail before staff approval.",
  },
  {
    id: "seminar-jacket", name: "Gray seminar jacket", category: "Clothing", location: "Seminar room", stage: "verify",
    lost: "A gray jacket went missing from a chair during a seminar break.",
    found: "A similar gray jacket was found on the seminar room coat rack.",
    clue: "Time and venue align. The report pair is plausible.",
    outcome: "The owner can answer questions about a hidden label or detail.",
  },
  {
    id: "canteen-lunchbox", name: "Green lunch container", category: "Accessories", location: "Canteen", stage: "monitoring",
    lost: "A green lunch container was misplaced near the canteen window.",
    clue: "The loss report is searchable and awaits an opposite report from the campus.",
    outcome: "Monitoring continues without a match notification.",
  },
  {
    id: "exhibit-notebook", name: "Spiral exhibit notebook", category: "Books", location: "Exhibition gallery", stage: "monitoring",
    lost: "A striped notebook went missing during an exhibition.",
    found: "A similar notebook was found several weeks later.",
    clue: "The discovery falls outside the automatic matching window.",
    outcome: "The report remains open for a more recent eligible match.",
  },
  {
    id: "library-pouch", name: "Striped pencil pouch", category: "Bags", location: "Library study area", stage: "monitoring",
    lost: "A striped pouch was reported missing around closing time.",
    found: "A similar pouch was stored in lost property before the reported loss.",
    clue: "The discovery predates the reported loss, so the pair fails the time rule.",
    outcome: "The system continues monitoring eligible reports.",
  },
  {
    id: "lab-adapter", name: "USB-C adapter", category: "Electronics", location: "Physics lab", stage: "monitoring",
    lost: "A USB-C display adapter was reported lost near the physics lab.",
    found: "An adapter with a similar casing was reported on a different campus.",
    clue: "The system scopes automatic matches to the campus attached to the report.",
    outcome: "No cross-campus notice was sent.",
  },
  {
    id: "gallery-messenger-bag", name: "Gallery messenger bag", category: "Bags", location: "Exhibition gallery", stage: "closed",
    lost: "A small charcoal messenger bag was reported lost in the gallery.",
    found: "A charcoal bag with a similar strap was handed in.",
    clue: "Visually similar exteriors produced a candidate; private evidence did not align.",
    outcome: "Campus staff rejected the match. The loss report can still receive other matches.",
  },
  {
    id: "pavilion-carabiner", name: "Key ring with carabiner", category: "Keys", location: "Sports pavilion", stage: "closed",
    lost: "A blue carabiner with keys was reported missing at the pavilion.",
    found: "Two close-looking key rings were recovered near the pavilion.",
    clue: "Staff approved one pair and the owner confirmed its return.",
    outcome: "The alternative match was closed when the confirmed handover completed.",
  },
  {
    id: "courtyard-backpack", name: "Olive daypack", category: "Bags", location: "Courtyard", stage: "closed",
    lost: "An olive daypack went missing after a courtyard meetup.",
    found: "An olive pack was recovered nearby.",
    clue: "The owner spotted a clear difference in the pockets during comparison.",
    outcome: "The owner rejected this candidate and the original report stayed open.",
  },
  {
    id: "printing-stylus", name: "Tablet stylus", category: "Electronics", location: "Print studio", stage: "closed",
    lost: "A white tablet stylus went missing during a print session.",
    found: "A similar stylus was recovered at the print desk.",
    clue: "The exterior looked similar; staff determined it belonged to another approved case.",
    outcome: "The unused match was closed and no duplicate pickup was authorized.",
  },
];

export function findDemoCase(id: string) {
  return DEMO_CASES.find((sample) => sample.id === id);
}
