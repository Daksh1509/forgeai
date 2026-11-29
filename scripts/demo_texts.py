"""Source text of the synthetic demo documents (fictional company: Oceanic Marine Services).
Synthesized by Claude (Anthropic) from the specs in demos/prompts/synthesis_*.md - every figure below is
invented for testing and is deliberately specific so that answers can be checked."""

HR_DOCS = {
"01_leave_policy.pdf": ("Oceanic Marine Services - Shore Staff Leave Policy (v3.2, effective 1 April 2026)", [
 ("1. Annual leave",
  "Shore staff earn 24 working days of paid annual leave per calendar year, accrued at 2 days per month. "
  "New joiners accrue leave from their date of joining, but staff on probation may only take accrued leave after "
  "completing 3 months of service. Up to 5 unused days carry over to the next year and must be used by 31 March, "
  "after which they lapse. Annual leave cannot be encashed, except on resignation, when up to 10 accrued days are "
  "paid out in the final settlement."),
 ("2. Applying for leave",
  "Request leave through the HR portal at least 7 calendar days in advance for any leave longer than 3 working days. "
  "Shorter leave needs 1 working day of notice. The line manager must respond within 2 working days. Leave of more "
  "than 10 consecutive working days also needs the approval of the department head."),
 ("3. Sick leave",
  "Staff receive 12 days of paid sick leave per year; unused sick leave does not carry over. Inform your line manager "
  "before 9:00 am on the first day of absence. A medical certificate from a registered medical practitioner is "
  "required from the 3rd consecutive sick day. Absence beyond 12 days in a year is deducted from annual leave first "
  "and then treated as unpaid leave."),
 ("4. Parental leave",
  "Maternity leave is 26 weeks of paid leave for the first two children and 12 weeks for the third child. Paternity "
  "leave is 10 working days of paid leave, to be taken within 3 months of the birth. Adoption leave is 12 weeks of "
  "paid leave."),
 ("5. Bereavement and compassionate leave",
  "Bereavement leave is 5 working days for the death of an immediate family member (spouse, child, parent or sibling) "
  "and 2 working days for extended family. Compassionate leave of up to 10 days is available as unpaid leave with the "
  "approval of the department head."),
 ("6. Public holidays",
  "The company observes 12 gazetted public holidays each year plus 2 optional floating holidays. The list is "
  "published in the annual calendar every January. Floating holidays must be selected through the HR portal by "
  "15 December of that year."),
 ("7. Illness during business travel",
  "If you fall ill while travelling on company business, inform your line manager and HR within 24 hours. The sick "
  "leave rules in section 3 apply. Medical expenses incurred during business travel are handled under the Travel "
  "and Expense Policy, not under this policy."),
]),
"02_working_practices_and_conduct.pdf": ("Oceanic Marine Services - Working Practices, Remote Work and Code of Conduct (v2.4)", [
 ("1. Working hours",
  "Office hours are 9:00 am to 5:30 pm, Monday to Friday, with a 45-minute lunch break. Core collaboration hours, "
  "when everyone should be reachable, are 10:30 am to 4:00 pm."),
 ("2. Remote work",
  "Staff who have completed probation may work remotely up to 2 days per week with line manager approval recorded "
  "in the HR portal. Fully remote working is not permitted. Working from outside India is not permitted without "
  "approval from both HR and IT Security, and is limited to 30 days per calendar year."),
 ("3. Home-office support",
  "Approved remote workers receive a one-time equipment allowance of Rs 15,000 after probation and an internet "
  "reimbursement of Rs 1,000 per month. Claims are made under the Travel and Expense Policy process."),
 ("4. Dress code",
  "The dress code is business casual. Formal business dress is expected for client and port authority visits. "
  "Safety footwear and a high-visibility vest are mandatory in port and dock areas."),
 ("5. Gifts and hospitality",
  "Gifts with a value above Rs 5,000 must be declared to Compliance within 7 days of receipt and may have to be "
  "returned. Cash gifts are never accepted. Supplier hospitality above Rs 3,000 per event needs prior approval from "
  "the department head."),
 ("6. Conflicts of interest",
  "Declare any potential conflict of interest in writing to your line manager and Compliance. Outside employment in "
  "the marine services industry needs the written approval of the CEO."),
 ("7. Harassment and reporting",
  "The company has zero tolerance for harassment. Report concerns through the HR portal, to the Internal Committee, "
  "or to the independent ombudsperson, ideally within 90 days of the incident; later complaints are considered case "
  "by case. Investigations are completed within 60 days. Retaliation against anyone who reports in good faith is "
  "prohibited."),
 ("8. Disciplinary process",
  "The standard steps are a verbal warning, a written warning, a final warning and then termination. Serious "
  "misconduct may skip steps. Employees may bring a colleague to any disciplinary hearing."),
 ("9. Notice periods",
  "The notice period is 1 month during probation, 2 months for confirmed staff and 3 months for managers."),
]),
"03_travel_and_expense_policy.pdf": ("Oceanic Marine Services - Travel and Expense Policy (v4.0)", [
 ("1. Booking travel",
  "Book all travel through the Oceanic Travel Portal at least 7 days ahead for domestic trips and 14 days ahead for "
  "international trips. Exceptions need the approval of the department head."),
 ("2. Flights and hotels",
  "Fly economy for flights of up to 6 hours and premium economy for flights over 6 hours. Business class needs "
  "CEO approval. The hotel cap is Rs 6,000 per night in Mumbai, Delhi, Bengaluru and Chennai, Rs 4,000 per night "
  "elsewhere in India and US$150 per night internationally."),
 ("3. Daily allowance",
  "A daily allowance of Rs 1,500 for domestic travel and US$60 for international travel is paid when travel lasts "
  "more than 8 hours. The allowance is halved when meals are provided at the event."),
 ("4. Claims",
  "Submit expense claims within 30 days of returning from travel. A receipt is required for every single item above "
  "Rs 500. Approved claims are paid within 10 working days. Late claims need a written justification from the "
  "department head. Foreign currency expenses are converted at the company treasury rate on the date of the "
  "transaction."),
 ("5. Approval limits",
  "Claims up to Rs 10,000 are approved by the line manager. Claims from Rs 10,001 to Rs 50,000 are approved by the "
  "department head. Claims above Rs 50,000 need CFO approval."),
 ("6. Items that are not reimbursed",
  "The company does not reimburse alcohol, fines or penalties, personal entertainment, minibar charges or the "
  "travel costs of spouses and family members."),
 ("7. Medical expenses during travel",
  "Medical expenses incurred during business travel are reimbursed under the company travel insurance up to "
  "Rs 5,00,000 per trip. Submit the hospital bill and a medical certificate. The employee must inform the line "
  "manager and HR within 24 hours of falling ill, as set out in the Leave Policy."),
]),
}

SPARES_DOCS = {
"supplier_terms.pdf": ("Oceanic Marine Services - Approved Supplier Terms (revision 2026-Q4)", [
 ("General terms",
  "All prices in the spares catalogue are in US dollars and exclude taxes. Prices are valid for 90 days from the "
  "quotation date. The minimum order value is US$500 per purchase order, except for supplier S05, where it is US$300. "
  "Volume discounts apply to the total value of a single purchase order before freight and are not cumulative "
  "across purchase orders."),
 ("S01 - Rotterdam Marine Parts BV (Netherlands)",
  "Payment terms are Net 45 days. A discount of 5% applies to a single purchase order of US$10,000 or more and 8% "
  "to US$25,000 or more. Freight is FOB Rotterdam. An expedite fee of 15% of the line value applies to rush "
  "shipments. Warranty is 12 months. Returns are accepted within 30 days with a 10% restocking fee."),
 ("S02 - Singapore Ship Chandlers Pte Ltd (Singapore)",
  "Payment terms are Net 30 days. A discount of 3% applies to a single purchase order of US$5,000 or more and 6% "
  "to US$20,000 or more. Freight is CIF to the port of delivery. The expedite fee is 20% of the line value. "
  "Warranty is 6 months. Returns are accepted within 14 days with a 15% restocking fee."),
 ("S03 - Hamburg Engine Components GmbH (Germany)",
  "Payment terms are Net 60 days. A discount of 4% applies to a single purchase order of US$15,000 or more and 7% "
  "to US$40,000 or more. Freight is FOB Hamburg. The expedite fee is 10% of the line value. Warranty is 24 months. "
  "Unopened items can be returned within 45 days at no charge; opened items carry a 10% restocking fee."),
 ("S04 - Fujairah Marine Supplies LLC (UAE)",
  "Payment terms are Net 30 days. A single discount tier of 5% applies to a purchase order of US$8,000 or more. "
  "Freight is CIF to the port of delivery. The expedite fee is 25% of the line value. Warranty is 12 months. "
  "Returns are accepted within 21 days with a 12% restocking fee."),
 ("S05 - Mumbai Offshore Spares Pvt Ltd (India)",
  "Payment terms are Net 15 days. No volume discount is offered. Delivery is ex-works Mumbai. The expedite fee is "
  "5% of the line value. Warranty is 12 months. Returns are accepted within 30 days at no charge."),
]),
"procurement_procedure.pdf": ("Oceanic Marine Services - Fleet Spares Procurement Procedure (v5.1)", [
 ("1. Requisitions",
  "All spares purchases are raised on requisition form SP-12 in the Fleet Portal and may only be placed with "
  "suppliers on the approved supplier list (S01 to S05)."),
 ("2. Approval thresholds",
  "Approval depends on the total purchase order value after volume discount. Up to US$2,000 is approved by the "
  "Technical Superintendent. From US$2,001 to US$20,000 needs the Fleet Manager. Above US$20,000 needs the "
  "Technical Director. Three written quotes are required for any purchase order above US$5,000."),
 ("3. Emergency purchases",
  "For parts marked Critical in the catalogue, where vessel stock is zero or the vessel will be in port within "
  "7 days, any approved supplier may be used. The Fleet Manager gives verbal approval and the paperwork must be "
  "completed within 48 hours."),
 ("4. Delivery and documents",
  "Spares are delivered to the vessel through the port agent. Delivery documents are the commercial invoice, the "
  "packing list and, for Critical parts, a certificate of conformity. Report rejected or damaged items within "
  "7 days of receipt."),
 ("5. Lead times",
  "Catalogue lead times are calendar days from purchase order confirmation to dispatch. Allow an extra 5 to 10 days "
  "for sea freight or 2 to 4 days for air freight."),
 ("6. Stock policy",
  "Critical parts must never fall below their reorder level. When stock_qty is at or below reorder_level, the "
  "Technical Superintendent must raise a requisition and notify the Fleet Manager."),
]),
}

CATALOGUE_ITEMS = [  # (description, category, vessel_class, base_price, critical)
 ("Fuel injector nozzle 6S50", "Engine", "Tanker", 1850, True), ("Fuel injector nozzle 7S60", "Engine", "Bulk", 2100, True),
 ("Lube oil filter element", "Engine", "All", 145, False), ("Cylinder liner O-ring kit", "Engine", "All", 320, False),
 ("Turbocharger gasket set", "Engine", "Container", 480, False), ("Piston ring set 500mm", "Engine", "Bulk", 2650, True),
 ("Exhaust valve spindle", "Engine", "Tanker", 4200, True), ("Starting air valve", "Engine", "All", 960, True),
 ("Centrifugal pump seal kit", "Pumps", "All", 210, False), ("Ballast pump impeller", "Pumps", "Bulk", 1750, True),
 ("Cargo pump bearing", "Pumps", "Tanker", 890, False), ("Fire pump mechanical seal", "Pumps", "All", 540, True),
 ("Bilge pump motor 7.5kW", "Pumps", "All", 1380, False), ("Fresh water pump coupling", "Pumps", "All", 175, False),
 ("Generator AVR module", "Electrical", "All", 1250, True), ("Navigation light LED 112.5deg", "Electrical", "All", 95, False),
 ("Circuit breaker 400A", "Electrical", "All", 760, False), ("Battery bank 24V 200Ah", "Electrical", "All", 1120, False),
 ("Shaft earthing brush set", "Electrical", "Container", 135, False), ("Radar magnetron", "Electrical", "All", 2300, True),
 ("Deck crane wire rope 28mm", "Deck", "Bulk", 1450, False), ("Mooring rope 64mm 220m", "Deck", "All", 1890, False),
 ("Hatch cover rubber seal 40m", "Deck", "Bulk", 620, False), ("Anchor chain shackle 76mm", "Deck", "All", 410, False),
 ("Windlass brake lining", "Deck", "All", 285, False), ("Gangway wire sling", "Deck", "All", 160, False),
 ("Fire extinguisher 9kg dry powder", "Safety", "All", 85, True), ("Lifejacket SOLAS adult", "Safety", "All", 48, True),
 ("EPIRB 406MHz", "Safety", "All", 690, True), ("Immersion suit", "Safety", "All", 320, True),
 ("Fixed CO2 bottle 45kg refill", "Safety", "All", 380, True), ("Gas detector sensor H2S", "Safety", "Tanker", 215, True),
 ("Hydraulic hose 1in 5m", "Hydraulics", "All", 175, False), ("Steering gear seal kit", "Hydraulics", "All", 730, True),
 ("Hydraulic oil filter", "Hydraulics", "All", 98, False), ("Crane hydraulic cylinder", "Hydraulics", "Bulk", 3900, False),
 ("Purifier disc stack", "Engine", "All", 2750, False), ("Boiler burner nozzle", "Engine", "Tanker", 340, False),
 ("Oily water separator filter", "Pumps", "All", 560, True), ("Sea water cooler gasket", "Engine", "All", 230, False),
 ("Governor actuator", "Engine", "Container", 3350, True), ("Air compressor valve plate", "Engine", "All", 410, False),
 ("Tank level transmitter", "Electrical", "Tanker", 1580, False), ("Cargo hold bilge alarm sensor", "Electrical", "Bulk", 270, False),
 ("Container lashing rod 2.5m", "Deck", "Container", 62, False), ("Twistlock set", "Deck", "Container", 38, False),
 ("Life raft servicing kit", "Safety", "All", 440, False), ("Smoke detector head", "Safety", "All", 55, False),
 ("Stern tube seal ring", "Engine", "All", 5200, True), ("Rudder carrier bearing", "Hydraulics", "All", 6100, True),
]


PORT_DOCS = {
"port_call_procedure.pdf": ("Oceanic Marine Services - Port Call Procedure (revision 2026-11)", [
 ("Pre-arrival notice",
  "The master must send the pre-arrival notice to the port agent at least 72 hours before the estimated time of "
  "arrival (ETA). If the voyage is shorter than 72 hours, the notice is sent at departure. The notice states the "
  "ETA, the arrival draft, the cargo on board and any defects affecting manoeuvring."),
 ("Pilotage and tugs",
  "Pilotage is compulsory at every port in the berth directory marked pilot required. The pilot station must be "
  "called 2 hours before arrival. Vessels over 40,000 gross tonnes must use two tugs. Tug orders are placed by the "
  "port agent, not by the vessel."),
 ("Weather limits for berthing",
  "Berthing manoeuvres are suspended when the sustained wind at the berth exceeds 25 knots, or when the wave "
  "height at the pilot boarding ground exceeds 2.5 metres. The master decides whether to anchor and wait. Any "
  "suspension must be reported to the Duty Superintendent within 30 minutes."),
 ("Delays and late arrival",
  "If the ETA changes by more than 6 hours, the master must send a revised notice to the port agent. A delay of "
  "more than 24 hours must also be reported to the Duty Superintendent, who informs the charterer."),
 ("Bunkering",
  "Bunkering is permitted only at a berth or anchorage approved by the port authority and only in winds below "
  "20 knots. The chief engineer must be present throughout. Bunker delivery notes are retained for 3 years."),
]),
"port_safety_rules.pdf": ("Oceanic Marine Services - Port Safety and Security Rules", [
 ("Gangway and access control",
  "A gangway watch is kept at all times while the vessel is alongside. Every visitor is logged with name, company "
  "and time in and out. Visitors without a permit are not allowed beyond the gangway."),
 ("Hot work in port",
  "Hot work alongside needs a written hot work permit signed by the master and the port authority. A fire watch "
  "must remain on station for 60 minutes after the work ends."),
 ("Security level",
  "The ship security officer must confirm the port security level on arrival. At security level 2 or higher, all "
  "stores are inspected before loading and shore leave needs the master's approval."),
 ("Incident reporting",
  "Any injury, spill or collision in port must be reported to the Duty Superintendent immediately and to the port "
  "authority within 1 hour. A written report follows within 24 hours."),
]),
}

PORT_BERTHS = [  # port, country, max_draft_m, pilot_required, tugs_available, typical_wait_hours
 ("Rotterdam", "Netherlands", 16.5, "Yes", 12, 4), ("Singapore", "Singapore", 15.0, "Yes", 20, 6),
 ("Fujairah", "UAE", 14.0, "Yes", 8, 8), ("Durban", "South Africa", 12.8, "Yes", 6, 12),
 ("Piraeus", "Greece", 14.5, "Yes", 7, 5), ("Houston", "USA", 13.7, "Yes", 10, 10),
 ("Mumbai", "India", 11.5, "Yes", 5, 14), ("Antwerp", "Belgium", 15.2, "Yes", 9, 3),
 ("Santos", "Brazil", 13.2, "Yes", 6, 16), ("Colombo", "Sri Lanka", 14.0, "No", 4, 7),
]


# A fourth, deliberately different domain for a cold on-camera run (never pre-run).
IT_DOCS = {
"it_acceptable_use.pdf": ("Northwind Logistics - IT Acceptable Use Policy (version 3.2)", [
 ("Passwords and access",
  "Passwords must be at least 14 characters and are changed every 180 days. Multi-factor authentication is "
  "mandatory for email, the VPN and the finance system. Sharing a password with anyone, including IT staff, is a "
  "disciplinary offence."),
 ("Personal devices",
  "Personal phones may read company email only through the managed mail app. Personal laptops may not connect to the "
  "corporate network. Company data must never be saved to personal cloud storage."),
 ("Software installation",
  "Only software on the approved software list may be installed. Requests for other software go through the IT "
  "service desk and are answered within 5 working days. Installing unlicensed software is prohibited."),
 ("Reporting a security incident",
  "A lost device or a suspected phishing email must be reported to the IT service desk within 2 hours. The service "
  "desk is open 24 hours on weekdays. Do not forward a suspected phishing email to colleagues."),
]),
"hardware_refresh_policy.pdf": ("Northwind Logistics - Hardware Refresh and Support Policy", [
 ("Laptop refresh cycle",
  "Standard laptops are refreshed every 4 years. Developer laptops are refreshed every 3 years. A device that fails "
  "inside its refresh cycle is repaired or replaced at no cost to the employee."),
 ("Lost or damaged equipment",
  "Lost equipment must be reported to the IT service desk and to the line manager. Damage caused by negligence may "
  "be charged to the employee up to a maximum of 25% of the device value."),
 ("Remote support",
  "Remote support sessions are only started by the IT service desk and only with the employee's consent. Support "
  "staff never ask for a password. Support tickets are prioritised: P1 within 1 hour, P2 within 4 hours, P3 within 2 "
  "working days."),
 ("Leaving the company",
  "All equipment must be returned on the last working day. Access is disabled at 18:00 on that day."),
]),
}
IT_ASSETS = [  # model, role, purchase_price_usd, warranty_months, stock
 ("ThinkPad T14", "Standard", 1150, 36, 14), ("ThinkPad P1", "Developer", 2450, 36, 5),
 ("MacBook Air 13", "Standard", 1099, 12, 9), ("MacBook Pro 16", "Developer", 2899, 12, 3),
 ("Dell Latitude 5440", "Standard", 1020, 36, 21), ("Dell XPS 15", "Developer", 2199, 24, 4),
 ("HP EliteBook 840", "Standard", 1240, 36, 11), ("Surface Laptop 5", "Standard", 1349, 24, 7),
]
