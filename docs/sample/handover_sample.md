# Workstream handover notes: Kestrel Bay Analytics \(fictional\)

Run date 2026-12-06. Phase: Due diligence. Sample findings written for the sample, not a live model run. Nothing here is final until a person signs off the run. Owners are proposed role titles; stages and integration actions are the agents' proposals.

Approvals: this run has none until a person signs it off. The only other approvals the platform records for a deal are the gatekeeper's route releases, in the routing log and the handover notes. Any approval, clearance or sign-off that the answer or a finding mentions is the model's statement, not a record.

## Legal: RED

- **Proposed owner:** General Counsel
- **What the agent read:** legal/ai\_model\_terms.txt; legal/customer\_agreement\_brightwell.txt; legal/ip\_assignment\_founders.txt
- **What the agent was asked to check:** change of control clauses and termination rights; who owns the intellectual property; exclusivity and other restrictions on the business; automatic renewals and notice periods; AI supplier terms: who owns models and outputs, and what the supplier may do with the company's data
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- LEGAL-1 (score 9, HIGH, before signing, Open): Largest customer can terminate on a change of control. Proposed integration action: Agree a Brightwell retention plan and a joint customer call for Day 1.
- LEGAL-2 (score 9, HIGH, before signing, Open): Core forecasting engine may not belong to the company. Proposed integration action: Make a signed assignment of the 2021 code a condition of completion.
- LEGAL-3 (score 4, MEDIUM, before completion, Open): Exclusivity limits growth with other UK grocers. Proposed integration action: Keep the buyer's grocery work separate until the clause is renegotiated.
- LEGAL-4 (score 4, MEDIUM, before completion, Open): The AI model supplier may use the company's prompts and outputs. Proposed integration action: Opt out before Day 1 and move to the buyer's negotiated AI terms.

**In good shape**

- Nothing reported

**Where each finding came from** (set by code, never by the agent)

- LEGAL-1: legal\_agent; model: no model called \(written sample replies\); code: sample run; document: legal/customer\_agreement\_brightwell.txt (SHA-256 89f1b76e7253)
- LEGAL-2: legal\_agent; model: no model called \(written sample replies\); code: sample run; document: legal/ip\_assignment\_founders.txt (SHA-256 d2ebbcf9a10e)
- LEGAL-3: legal\_agent; model: no model called \(written sample replies\); code: sample run; document: legal/customer\_agreement\_brightwell.txt (SHA-256 89f1b76e7253)
- LEGAL-4: legal\_agent; model: no model called \(written sample replies\); code: sample run; document: legal/ai\_model\_terms.txt (SHA-256 252d821dbc28)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## Finance: RED

- **Proposed owner:** CFO
- **What the agent read:** finance/investor\_presentation\_notes.txt; finance/loan\_facility.txt; finance/management\_accounts\_fy2026.txt
- **What the agent was asked to check:** how much revenue depends on a few customers; debt that must be repaid on a sale; one-off items added back to profit; deferred revenue; revenue growth; AI costs, and claims about AI made to investors that the figures do not support
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- FINANCE-1 (score 6, HIGH, before completion, Open): Loan must be repaid in full on completion. Proposed integration action: Fund the repayment and fee in the completion cash plan.
- FINANCE-2 (score 6, MEDIUM, before signing, Disputed): Revenue depends heavily on one customer. Proposed integration action: Put Brightwell revenue on the weekly integration dashboard.
- FINANCE-4 (score 6, MEDIUM, before signing, Open): AI savings claimed to investors have no supporting analysis. Proposed integration action: Keep the 30% claim out of the synergy case until it is tested.
- FINANCE-3 (score 3, LOW, before signing, Open): Profit includes £0.4m of one-off costs added back. Proposed integration action: Rebase the integration budget on profit before add-backs.
- FINANCE-5 (score 1, LOW, first 100 days, Open): AI and cloud spend more than doubled. Proposed integration action: Bring AI spend into the buyer's cost review.

**Disputed by another department**

- FINANCE-2: Revenue depends heavily on one customer. Legal challenges: Should be HIGH: that customer can terminate on a change of control.

**In good shape**

- FINANCE-6 Revenue grew strongly year on year

**Where each finding came from** (set by code, never by the agent)

- FINANCE-1: finance\_agent; model: no model called \(written sample replies\); code: sample run; document: finance/loan\_facility.txt (SHA-256 beaad666520b)
- FINANCE-2: finance\_agent; model: no model called \(written sample replies\); code: sample run; document: finance/management\_accounts\_fy2026.txt (SHA-256 b19fe3a35249)
- FINANCE-4: finance\_agent; model: no model called \(written sample replies\); code: sample run; document: finance/investor\_presentation\_notes.txt (SHA-256 370a62067b90)
- FINANCE-3: finance\_agent; model: no model called \(written sample replies\); code: sample run; document: finance/management\_accounts\_fy2026.txt (SHA-256 b19fe3a35249)
- FINANCE-5: finance\_agent; model: no model called \(written sample replies\); code: sample run; document: finance/investor\_presentation\_notes.txt (SHA-256 370a62067b90)
- FINANCE-6: finance\_agent; model: no model called \(written sample replies\); code: sample run; document: finance/management\_accounts\_fy2026.txt (SHA-256 b19fe3a35249)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## Commercial: AMBER

- **Proposed owner:** Chief Commercial Officer
- **What the agent read:** commercial/customer\_contracts\_summary.txt; commercial/supplier\_terms.txt
- **What the agent was asked to check:** customer renewals and losses; service credits and fee reductions; dependence on single suppliers and their terms; what customers are promised about AI features
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- COMMERCIAL-3 (score 4, MEDIUM, before Day 1, Open): The platform depends on one cloud provider's standard terms. Proposed integration action: Move the platform onto the buyer's negotiated cloud contract.
- COMMERCIAL-4 (score 4, MEDIUM, before completion, Open): Contracts promise 90% forecast accuracy from the AI engine. Proposed integration action: Measure accuracy each month from Day 1 and report it to customers.
- COMMERCIAL-2 (score 1, LOW, first 100 days, Open): Service credits can cut fees by 20% on three contracts. Proposed integration action: Freeze changes to the three affected services until service levels are stable.

**In good shape**

- COMMERCIAL-1 Customers renew: 19 of 23 contracts renewed in 2026, none lost

**Where each finding came from** (set by code, never by the agent)

- COMMERCIAL-3: commercial\_agent; model: no model called \(written sample replies\); code: sample run; document: commercial/supplier\_terms.txt (SHA-256 d0e946960250)
- COMMERCIAL-4: commercial\_agent; model: no model called \(written sample replies\); code: sample run; document: commercial/customer\_contracts\_summary.txt (SHA-256 7a351dc084b0)
- COMMERCIAL-2: commercial\_agent; model: no model called \(written sample replies\); code: sample run; document: commercial/customer\_contracts\_summary.txt (SHA-256 7a351dc084b0)
- COMMERCIAL-1: commercial\_agent; model: no model called \(written sample replies\); code: sample run; document: commercial/customer\_contracts\_summary.txt (SHA-256 7a351dc084b0)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## Tax: GREEN

- **Proposed owner:** Head of Tax
- **What the agent read:** tax/hmrc\_correspondence.txt; tax/tax\_computations\_summary.docx
- **What the agent was asked to check:** filing record and open enquiries; tax reliefs claimed and how well they are supported; tax that could fall due on or after the sale; AI development costs included in R&D relief claims
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- TAX-2 (score 2, LOW, before completion, Open): R&D relief claim was not reviewed by an adviser. Proposed integration action: Have the buyer's tax adviser review the claim before the next filing.

**In good shape**

- TAX-1 Tax filings are up to date with no open enquiries

**Where each finding came from** (set by code, never by the agent)

- TAX-2: tax\_agent; model: no model called \(written sample replies\); code: sample run; document: tax/tax\_computations\_summary.docx (SHA-256 8688a1bcadbf)
- TAX-1: tax\_agent; model: no model called \(written sample replies\); code: sample run; document: tax/hmrc\_correspondence.txt (SHA-256 56454937c896)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## Compliance & privacy: AMBER

- **Proposed owner:** Chief Compliance Officer
- **What the agent read:** compliance/anti\_bribery\_policy.pdf; compliance/data\_protection\_register.txt
- **What the agent was asked to check:** data protection: transfers, assessments, records; anti-bribery and sanctions; AI systems: the rules that apply to them (such as the EU AI Act), impact assessments, and whether people are told they are dealing with AI
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- COMPLIANCE-1 (score 4, MEDIUM, before completion, Open): Customer reports are stored in the US without a transfer assessment. Proposed integration action: Complete a transfer assessment or move the reports to the UK before Day 1.
- COMPLIANCE-2 (score 2, MEDIUM, first 100 days, Open): No data protection impact assessment for the chatbot. Proposed integration action: Run the impact assessment within the first 100 days.

**In good shape**

- COMPLIANCE-3 Customers are told when they are talking to the chatbot
- COMPLIANCE-4 Anti-bribery policy and training in place

**Where each finding came from** (set by code, never by the agent)

- COMPLIANCE-1: compliance\_agent; model: no model called \(written sample replies\); code: sample run; document: compliance/data\_protection\_register.txt (SHA-256 88abbb5c346f)
- COMPLIANCE-2: compliance\_agent; model: no model called \(written sample replies\); code: sample run; document: compliance/data\_protection\_register.txt (SHA-256 88abbb5c346f)
- COMPLIANCE-3: compliance\_agent; model: no model called \(written sample replies\); code: sample run; document: compliance/data\_protection\_register.txt (SHA-256 88abbb5c346f)
- COMPLIANCE-4: compliance\_agent; model: no model called \(written sample replies\); code: sample run; document: compliance/anti\_bribery\_policy.pdf (SHA-256 8a5bb2f1c325)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## HR: AMBER

- **Proposed owner:** HR Director
- **What the agent read:** 2 HR document(s) (names held back: HR clean team)
- **What the agent was asked to check:** dependence on a few key people; missing non-compete or non-solicitation clauses; payments triggered by the sale; AI used on staff or job applicants (hiring, monitoring, performance)
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- HR-1 (score 6, MEDIUM, before signing, Open): Key engineers have no restrictive covenants. Proposed integration action: Agree retention terms with the four engineers before Day 1.
- HR-3 (score 2, MEDIUM, first 100 days, Open): An AI tool rejects some job applicants before a person sees them. Proposed integration action: Have a person review every rejection from Day 1.
- HR-2 (score 2, LOW, before completion, Open): Retention bonuses fall due on the sale. Proposed integration action: Pay through the buyer's payroll in the first month.
- HR-4 (score 1, LOW, first 100 days, Open): HR finding that may involve personal data \(detail with the HR reviewer\). Proposed integration action: Ask the HR reviewer.

**In good shape**

- Nothing reported

**Where each finding came from** (set by code, never by the agent)

- HR-1: hr\_agent; model: no model called \(written sample replies\); code: sample run; document: hr/\[held back\] (SHA-256 8736e441ef66)
- HR-3: hr\_agent; model: no model called \(written sample replies\); code: sample run; document: hr/\[held back\] (SHA-256 8736e441ef66)
- HR-2: hr\_agent; model: no model called \(written sample replies\); code: sample run; document: hr/\[held back\] (SHA-256 8512b1838709)
- HR-4: hr\_agent; model: no model called \(written sample replies\); code: sample run; document: hr/\[held back\] (SHA-256 8736e441ef66)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## Technology: RED

- **Proposed owner:** CTO
- **What the agent read:** it/encryption\_summary.txt; it/security\_review\_2026.txt; it/systems\_inventory.txt
- **What the agent was asked to check:** open security weaknesses; systems no longer supported by their vendor; AI tools and third-party models in use, and who checks their output; encryption and quantum readiness: where encryption is used, whether there is an inventory of it, older algorithms that would need replacing, and whether there is a plan to move to post-quantum cryptography
- **Still to confirm:** the agent read only the documents above. A checklist item with no finding may simply not be covered by them, so a person should confirm each one.

**Open items, most urgent first**

- TECH-1 (score 6, HIGH, before Day 1, Open): Administrator accounts lack multi-factor authentication. Proposed integration action: Turn on multi-factor authentication for every administrator before Day 1.
- TECH-2 (score 6, HIGH, before Day 1, Open): Two high-severity security findings are still open. Proposed integration action: Close both findings before connecting any system to the buyer's network.
- TECH-4 (score 4, MEDIUM, before Day 1, Open): Chatbot replies reach customers with no human review. Proposed integration action: Have a person sample chatbot replies every week from Day 1.
- TECH-3 (score 2, MEDIUM, first 100 days, Open): No inventory of encryption and no post-quantum plan. Proposed integration action: Build the encryption inventory into the buyer's post-quantum plan.

**In good shape**

- TECH-5 Customer data is encrypted at rest

**Where each finding came from** (set by code, never by the agent)

- TECH-1: it\_agent; model: no model called \(written sample replies\); code: sample run; document: it/systems\_inventory.txt (SHA-256 c79a00a492cf)
- TECH-2: it\_agent; model: no model called \(written sample replies\); code: sample run; document: it/security\_review\_2026.txt (SHA-256 7abf4ecb6a73)
- TECH-3: it\_agent; model: no model called \(written sample replies\); code: sample run; document: it/encryption\_summary.txt (SHA-256 abd4e6aa0e32)
- TECH-4: it\_agent; model: no model called \(written sample replies\); code: sample run; document: it/systems\_inventory.txt (SHA-256 c79a00a492cf)
- TECH-5: it\_agent; model: no model called \(written sample replies\); code: sample run; document: it/encryption\_summary.txt (SHA-256 abd4e6aa0e32)

**For the reviewer:** 0 rejected finding(s) or response(s), 0 flag(s) from this workstream's agent. Each is listed with its reason in the run record.

## Readiness for change (change agent)

- **What the agent read:** change/integration\_planning\_note.txt; change/staff\_pulse\_survey.txt
- Five readiness questions, this project's own method built on research by Armenakis and colleagues (1993) and Holt and colleagues (2007). A rating appears only with a quote from the change area; otherwise it is not yet known. A person checks each rating against its quote.

- **Need** (Do people see why change is needed?): not yet known. Nothing in the change area speaks to this yet.
- **Fit** (Is it the right change for the business?): not yet known. Nothing in the change area speaks to this yet.
- **Capability** (Can people do it: skills, training, time?): weak. No training plan for the buyer's systems exists yet. Source: change/integration\_planning\_note.txt: "No training plan for the buyer's systems has been prepared."
- **Leadership** (Are leaders visibly behind it?): not yet known. Nothing in the change area speaks to this yet.
- **Personal value** (What is in it for each person?): weak. Job security is the main worry, so few yet see anything in it for them. Source: change/staff\_pulse\_survey.txt: "The most common concern raised was job security after a sale."

**Milestones**

- Signing: 15 January 2027, 6 open item(s). Source: change/integration\_planning\_note.txt: "The target signing date is 15 January 2027."
- Completion: 31 March 2027, 7 open item(s). Source: change/integration\_planning\_note.txt: "The target completion date is 31 March 2027, which will also be Day 1."
- Day 1: 31 March 2027, 4 open item(s). Source: change/integration\_planning\_note.txt: "The target completion date is 31 March 2027, which will also be Day 1."
- Day 100: 8 July 2027, 6 open item(s). Source: change/integration\_planning\_note.txt: "The integration plan sets a review on 8 July 2027, Day 100."

**For the reviewer:** 0 rejected item(s), 0 flag(s) from the change agent.

## Need-to-know routing (routing agent and counsel's protocol)

- The routing agent proposes who else needs to know each finding and why. Counsel's protocol, enforced in code, decides. Deal-critical findings, and anything outside the protocol, wait for the gatekeeper. This is the audit trail: every route sent, held or refused, and why.

- LEGAL-1 to Finance: held for the gatekeeper. Decided by: protocol. Why: deal-critical, so counsel decides.
- LEGAL-1 to Commercial: held for the gatekeeper. Decided by: protocol. Why: deal-critical, so counsel decides.
- LEGAL-4 to Compliance & privacy: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- LEGAL-4 to Technology: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- FINANCE-2 to Legal: sent. Decided by: Buyer's competition counsel. Why: approved by Buyer's competition counsel \(deal-critical, so counsel decides\).
- FINANCE-2 to Commercial: sent. Decided by: Buyer's competition counsel. Why: approved by Buyer's competition counsel \(deal-critical, so counsel decides\).
- FINANCE-4 to Commercial: held for the gatekeeper. Decided by: protocol. Why: the protocol does not send competitively sensitive findings to commercial.
- COMMERCIAL-3 to Technology: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- COMMERCIAL-4 to Legal: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- TAX-2 to Finance: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- COMPLIANCE-1 to Technology: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- COMPLIANCE-1 to Legal: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- COMPLIANCE-2 to Technology: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- HR-2 to Finance: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- HR-3 to Compliance & privacy: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- TECH-4 to Compliance & privacy: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).
- TECH-4 to Commercial: sent. Decided by: protocol. Why: named by the agent that raised it \(general: allowed\).

## AI in the company: what the law may require (code, from a fixed rulebook)

- Each rule is fixed, cites its source and is triggered only by the words of the finding's quote. Conditions are for a person to confirm. It covers only the AI the agents found. Not legal advice.
- Covers the EU AI Act, EU and UK GDPR rules on automated decisions and impact assessments, and New York City's law on hiring tools, for the uses listed. Any provider or deployer of AI in the EU must also take measures to support its staff's AI literacy \(EU AI Act Article 4, as amended in 2026\). Other places and other laws: a person checks.

- **HR-3 An AI tool rejects some job applicants before a person sees them.** Source: hr/\[held back\]: "An AI tool screens job applications and rejects some before a person sees them, since early 2026."
  - High-risk: AI intended for the recruitment or selection of people, including placing targeted job adverts, analysing and filtering job applications and evaluating candidates. As a deployer, the company must give it human oversight and tell workers' representatives, affected workers and the people it decides about that it is used. EU AI Act, Annex III point 4\(a\); Article 26\(2\), \(7\) and \(11\); dates in Articles 111\(2\) and 113, from 2 December 2027. Condition: only if the AI is placed on the EU market or put into service in the EU, the company is established in the EU, or the AI's output is used in the EU \(EU AI Act, Article 2\(1\)\); a person confirms; unless the Article 6\(3\) exception applies \(no significant risk of harm\); it never applies where the system profiles people; a person confirms; for a system placed on the market or put into service before 2 December 2027, only if its design changes significantly from then \(Article 111\(2\)\); if the company built the system and supplies or uses it under its own name, it is also the provider, with heavier duties \(Article 16\). https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3
  - UK: a significant decision about a person, based on personal data and taken solely by automated means, needs safeguards: information about the decision, a way to make representations, human intervention on request, and a way to contest it. Stricter where special category data \(such as health\) is used. UK GDPR, Articles 22A to 22C \(Data \(Use and Access\) Act 2025, section 80\), from 5 February 2026. Condition: only if the decision is based on personal data, has a legal or similarly significant effect on the person, and has no meaningful human involvement; a person confirms. https://www.legislation.gov.uk/ukpga/2025/18/section/80
  - EU: people have the right not to be subject to a decision based solely on automated processing, including profiling, that has legal or similarly significant effects on them, unless it is necessary for a contract with them, authorised by law, or based on their explicit consent. Where it rests on a contract or consent, safeguards apply, at least the right to human intervention, to express their point of view and to contest the decision. Special category data may be used only in narrow cases. EU GDPR, Articles 3 and 22, from 25 May 2018. Condition: only if the EU GDPR applies: the company is established in the EU, or offers goods or services to, or monitors, people in the EU \(Article 3\); and only for significant decisions taken solely by automated means; a person confirms. https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679
  - A data protection impact assessment is required before processing likely to result in a high risk to people's rights and freedoms, in particular a systematic and extensive evaluation of people based on automated processing, including profiling, that leads to decisions with legal or similarly significant effects. The EU GDPR and the UK GDPR both set this duty in Article 35. EU GDPR and UK GDPR, Article 35 \(ICO guidance on DPIAs, under review after the Data \(Use and Access\) Act 2025\), from 25 May 2018. Condition: only where the processing is likely to result in a high risk to people; a person confirms. https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/data-protection-impact-assessments-dpias/when-do-we-need-to-do-a-dpia/
  - New York City: an automated employment decision tool used to screen candidates for hiring, or employees for promotion, needs a bias audit by an independent auditor within one year before use, a public summary of the results, and notice to candidates and employees at least 10 business days before it is used. New York City Local Law 144 of 2021 \(Department of Consumer and Worker Protection, AEDT FAQ\), from 5 July 2023 \(enforcement\). Condition: only for candidates or employees in New York City, and only where the tool substantially assists or replaces discretionary decisions; a person confirms. https://www.nyc.gov/assets/dca/downloads/pdf/about/DCWP-AEDT-FAQ.pdf
  - Where this AI came from: vendor held back: HR clean team; model held back: HR clean team; licence held back: HR clean team (each kept only if the quoted document says it).
  - Impact assessment (Article 27): Not required on the quoted words: Article 27 reaches public bodies, companies providing public services, and credit or insurance uses. A person confirms the company provides no public service.
- **COMPLIANCE-2 No data protection impact assessment for the chatbot.** Source: compliance/data\_protection\_register.txt: "No data protection impact assessment has been recorded for the support chatbot."
  - Transparency: an AI system meant to talk directly to people must tell them they are dealing with AI, unless that is obvious. The duty is on the system's provider: whoever develops it, or has it developed, and supplies or uses it under its own name. EU AI Act, Article 50\(1\); general date of application in Article 113, from 2 August 2026. Condition: only if the AI is placed on the EU market or put into service in the EU, the company is established in the EU, or the AI's output is used in the EU \(EU AI Act, Article 2\(1\)\); a person confirms; the company carries the duty only as the system's provider. https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50
  - A data protection impact assessment is required before processing likely to result in a high risk to people's rights and freedoms, in particular a systematic and extensive evaluation of people based on automated processing, including profiling, that leads to decisions with legal or similarly significant effects. The EU GDPR and the UK GDPR both set this duty in Article 35. EU GDPR and UK GDPR, Article 35 \(ICO guidance on DPIAs, under review after the Data \(Use and Access\) Act 2025\), from 25 May 2018. Condition: only where the processing is likely to result in a high risk to people; a person confirms. https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/data-protection-impact-assessments-dpias/when-do-we-need-to-do-a-dpia/
  - Where this AI came from: vendor not in the documents; model not in the documents; licence not in the documents (each kept only if the quoted document says it).
- **COMPLIANCE-3 Customers are told when they are talking to the chatbot.** Source: compliance/data\_protection\_register.txt: "The support chatbot tells customers they are talking to an automated assistant."
  - Transparency: an AI system meant to talk directly to people must tell them they are dealing with AI, unless that is obvious. The duty is on the system's provider: whoever develops it, or has it developed, and supplies or uses it under its own name. EU AI Act, Article 50\(1\); general date of application in Article 113, from 2 August 2026. Condition: only if the AI is placed on the EU market or put into service in the EU, the company is established in the EU, or the AI's output is used in the EU \(EU AI Act, Article 2\(1\)\); a person confirms; the company carries the duty only as the system's provider. https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50
  - Where this AI came from: vendor not in the documents; model not in the documents; licence not in the documents (each kept only if the quoted document says it).
- **TECH-4 Chatbot replies reach customers with no human review.** Source: it/systems\_inventory.txt: "The support chatbot answers customers directly, with no human review of its replies."
  - Transparency: an AI system meant to talk directly to people must tell them they are dealing with AI, unless that is obvious. The duty is on the system's provider: whoever develops it, or has it developed, and supplies or uses it under its own name. EU AI Act, Article 50\(1\); general date of application in Article 113, from 2 August 2026. Condition: only if the AI is placed on the EU market or put into service in the EU, the company is established in the EU, or the AI's output is used in the EU \(EU AI Act, Article 2\(1\)\); a person confirms; the company carries the duty only as the system's provider. https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50
  - Where this AI came from: vendor not in the documents; model third-party large language model; licence not in the documents (each kept only if the quoted document says it).
- **COMMERCIAL-4 Contracts promise 90% forecast accuracy from the AI engine.** Source: commercial/customer\_contracts\_summary.txt: "Customer contracts describe the forecasting engine as AI-powered and promise forecast accuracy of at least 90%."
  - No rule in the register matched: a person checks.
  - Where this AI came from: vendor not in the documents; model not in the documents; licence not in the documents (each kept only if the quoted document says it).
- **FINANCE-5 AI and cloud spend more than doubled.** Source: finance/investor\_presentation\_notes.txt: "Spend on AI models and cloud computing was £310,000 in the year to 31 March 2026"
  - No rule in the register matched: a person checks.
  - Where this AI came from: vendor not in the documents; model not in the documents; licence not in the documents (each kept only if the quoted document says it).

**Questions for the seller** (where the data room does not say where an AI system came from)

- Who supplies it, which model it is and under what licence or terms it is used: the data room does not say, for FINANCE-5 \(AI and cloud spend more than doubled\); COMMERCIAL-4 \(Contracts promise 90% forecast accuracy from the AI engine\); COMPLIANCE-2 \(No data protection impact assessment for the chatbot\); COMPLIANCE-3 \(Customers are told when they are talking to the chatbot\)
- Who supplies it and under what licence or terms it is used: the data room does not say, for TECH-4 \(Chatbot replies reach customers with no human review\)

## The AI the buyer inherits (code, not AI)

- Every AI system the findings name, joined across departments: how it came into the company, what the data room lacks for it, and what the buyer's own integration plan and value documents name near it, for General Counsel to confirm. Each test is a fixed rule on the documents' own words; a person confirms each row. Not legal advice.
- AI systems the findings name or quote, joined across departments; how each came in, what the data room lacks for it, and what the buyer's own plans name near it, all from the documents' own words by fixed rules. A system no document names, and wording the rules do not know, can be missed: a person checks.

- **An AI system \(held back: HR clean team\)**: found by HR.
  - Finding: HR-3 \(HR\): An AI tool rejects some job applicants before a person sees them
  - How it came in: not in the documents.
  - Where it came from: vendor held back: HR clean team; model held back: HR clean team; licence held back: HR clean team.
  - Law that may apply: EU AI Act Annex III 4\(a\); Art. 26; UK GDPR Arts. 22A to 22C; EU GDPR Art. 22; EU and UK GDPR Art. 35; New York City Local Law 144.
  - Missing: How it came in, its terms and any assessment: with the HR reviewer.
- **support chatbot** (runs on third-party language model): found by Compliance & privacy, Technology, Legal.
  - Finding: COMPLIANCE-2 \(Compliance & privacy\): No data protection impact assessment for the chatbot
  - Finding: COMPLIANCE-3 \(Compliance & privacy\): Customers are told when they are talking to the chatbot
  - Finding: TECH-4 \(Technology\): Chatbot replies reach customers with no human review
  - Finding: LEGAL-4 \(Legal\): The AI model supplier may use the company's prompts and outputs
  - How it came in: built on a supplier's model or service; third-party language model: bought from a supplier.
  - Where it came from: vendor not in the documents; model third-party large language model; licence not in the documents.
  - Law that may apply: EU AI Act Art. 50\(1\); EU and UK GDPR Art. 35.
  - Missing: The data room says an impact assessment for it is missing or not done \(compliance/data\_protection\_register.txt\).
  - The buyer's plan \(change/integration\_planning\_note.txt\) names it near a use the AI-law register lists under EU AI Act Annex III 4\(a\); Art. 26: high-risk; a new intended purpose could make the buyer's group its provider \(EU AI Act Article 25\(1\)\(c\)\); written as a plan for it. General Counsel confirms what the plan means.
- **forecasting engine** (also called AI forecasting engine, core forecasting engine): found by Commercial, Finance, Legal.
  - Finding: FINANCE-4 \(Finance\): AI savings claimed to investors have no supporting analysis
  - Finding: LEGAL-2 \(Legal\): Core forecasting engine may not belong to the company
  - Finding: COMMERCIAL-3 \(Commercial\): The platform depends on one cloud provider's standard terms
  - Finding: COMMERCIAL-4 \(Commercial\): Contracts promise 90% forecast accuracy from the AI engine
  - How it came in: built by the company; offered to customers: General Counsel confirms whether the company is its provider, the role with the most duties under the EU AI Act \(commercial/customer\_contracts\_summary.txt\).
  - Where it came from: vendor not in the documents; model not in the documents; licence not in the documents.
  - Law that may apply: no rule matched.
  - The deal's value documents name it (value/deal\_value\_case.txt).
- AI findings not tied to a named system: FINANCE-5.
- Read commercial/supplier\_terms.txt: 1 sentence(s) mention AI that no finding quotes.
- Read finance/investor\_presentation\_notes.txt: 1 sentence(s) mention AI that no finding quotes.
- Read it/systems\_inventory.txt: 1 sentence(s) mention AI that no finding quotes.
- Read tax/tax\_computations\_summary.docx: 1 sentence(s) mention AI that no finding quotes.

## Known exploited flaws and patching (code, not AI)

- What the data room says about keeping the target's systems patched, products whose maker's support has ended, and CVE numbers for a person to check against CISA's Known Exploited Vulnerabilities catalogue (the code does not hold the catalogue). Cyber Essentials v3.3 sets 14 days for high-risk and critical updates. Not legal or security advice.
- Read 15 document\(s\) the agents received \(HR documents and the buyer's own plans are not read\). It finds patching by plain words, products by name from Microsoft's lifecycle pages, and CVE numbers; a gap described in other words, a product not on its list, or a file the shield withheld can be missed.
- **How updates are installed:** the data room admits a gap (it document 3b85f46f, it document a8d81e9f).

Questions for the seller from this check:
- The security work it document 3b85f46f and it document a8d81e9f describe as open, late or out of support: which systems does it affect, are any of them reachable from the internet, how long has each item been open, and when will each be closed?

## The encryption the buyer inherits (code, not AI)

- Where the target's encryption must change, and by when: every method the data room names, against NIST's dates (NIST IR 8547, final: public-key methods deprecated after 2030 and disallowed after 2035), and the NCSC milestones (discovery and an initial plan by 2028, the highest-priority moves by 2031, all systems by 2035). A person confirms each line. Not legal or security advice.
- Read 15 document\(s\) the agents received \(HR documents and the buyer's own plans are not read\). It finds RSA, elliptic-curve, Diffie-Hellman, DSA and SHA-1 by name, and post-quantum methods by their standard names; a method named in other words, or in a file the shield withheld, can be missed.

- **RSA** (named as RSA-2048) in it document 2145e8fb: NIST deprecated after 2030, disallowed after 2035.
- **Encryption inventory:** the data room says there is none (it document 2145e8fb).
- **Post-quantum plan:** the data room says there is none (it document 2145e8fb).

**Encryption questions for the seller**

- Is there an inventory of where the company uses encryption \(a cryptographic bill of materials\)? If so, how complete is it, and who keeps it current?
- Is there a documented plan to move to post-quantum cryptography, with dates against the NCSC milestones \(discovery and an initial plan by 2028, the highest-priority moves by 2031 and all systems, services and products by 2035\)?
- RSA \(it document 2145e8fb\): which systems use it, what data does each protect, is any of it hardcoded or tied to hardware, and when will each move to a replacement? NIST deprecates it after 2030 and disallows it after 2035.
- Which suppliers provide or manage encryption for the company's systems, and which of their products will be ready for post-quantum cryptography before the end of 2030?
- Which data must stay confidential beyond 2030, and how is it encrypted in transit and at rest?

## Personal data crossing borders (code, not AI)

- Where the target's personal data goes across borders, and which rule each route falls under (UK and EU GDPR Chapter V: adequacy, a safeguard such as the IDTA, the Addendum or standard contractual clauses, or an exception; and the rule books for ten more seller countries). The code concludes nothing about whether a transfer is lawful: General Counsel decides. Not legal advice.
- Where the parties are (set by the deal team): seller United Kingdom, buyer Singapore, data room provider Ireland, buyer's hosting after completion not given.
- Every data room sentence \(HR documents left out\) that names a country, a cloud region or a place together with storing, sending or accessing data, plus the routes the deal creates. A place written in a way the lists do not know can be missed: a person checks.

- **United Kingdom to Singapore** (due diligence): the data room's personal data disclosed to the buyer's reviewers. UK GDPR Chapter V: needs a safeguard or an exception (no UK adequacy: the IDTA, the Addendum or binding corporate rules with a transfer risk assessment, or an exception).
- **United Kingdom to Singapore** (HR clean team): employee data for the buyer's HR clean team \(its documents are not read here\). UK GDPR Chapter V: needs a safeguard or an exception (no UK adequacy: the IDTA, the Addendum or binding corporate rules with a transfer risk assessment, or an exception).
- **United Kingdom to United States** (documents): data the documents say is held, sent or reached there. UK GDPR Chapter V: covered only in part (UK adequacy only for personal information transferred under the UK Extension to the EU-US Data Privacy Framework; otherwise a safeguard). Documents: compliance document 90af007d. Says a safeguard is missing: compliance document 90af007d.
- **United Kingdom to not given** (buyer's plan): the target's systems moved onto the buyer's after completion. UK GDPR Chapter V: a person checks (where it goes was not given). Documents: value document d8356867.
- **United Kingdom to Ireland** (data room): documents uploaded to the data room provider. UK GDPR Chapter V: covered by adequacy (UK adequacy regulations).

**Data transfer questions for the seller**

- Is the recipient of the data held in the United States \(compliance document 90af007d\) certified under the EU-US Data Privacy Framework and its UK Extension? If not, which safeguard covers it? Please share it and its transfer risk assessment.

## Deal-stopping checks: filings and staff consultation (code, not AI)

- Foreign investment screening, merger control and staff information and consultation for each country a group company is in, the buyer's own merger control, and the EU and regional rules, each from its regulator or statute. The code lists triggers and waiting periods; it never decides that a filing applies. Not legal advice.
- 4 rules listed for 1 country or countries where the seller's group companies are, the buyer's country, and the EU and regional regimes they belong to; rule books held for 14 countries, the EU, COMESA, the East African Community and ECOWAS, read on 11 Dec 2026. Merger control can also apply wherever the buyer or the target sells: a person checks the other countries.

- **United Kingdom, investment screening: National Security and Investment Act 2021** (the UK government; mandatory where triggered; completion waits for clearance). The seller is in the United Kingdom. Trigger: Gaining control \(shares or votes rising past 25%, past 50%, or to 75% or more\) of an entity active in one of the 17 sensitive areas, such as defence, artificial intelligence, data infrastructure, energy, communications and cryptographic authentication; mandatory notification covers entities, not assets. Clock: review: 30 working days from the notification is accepted \(acceptance took a median of 11 working days in 2025-26\); assessment, if called in: 30 working days from the call-in notice; additional period: 45 working days from the end of the assessment period. Completing a notifiable acquisition without approval makes it void, and civil penalties reach 5% of global turnover or £10 million, whichever is greater. On 12 Mar 2026 the government confirmed the 17 areas become 19 \(Water added; Critical Minerals and Semiconductors on schedules of their own\): a person checks which areas are in force on the signing date. Outside the mandatory areas notification is voluntary, but the government can call in an acquisition up to 5 years after it took place \(6 months from becoming aware of it\). Source: https://www.gov.uk/guidance/national-security-and-investment-act-guidance-on-acquisitions, https://www.legislation.gov.uk/ukpga/2021/25/section/14, https://www.gov.uk/government/publications/national-security-and-investment-act-2021-annual-report-2025-26/national-security-and-investment-act-2021-annual-report-2025-26-html, https://kpmg.com/uk/en/insights/legal/what-is-in-what-is-out.html (read 11 Dec 2026).
- **United Kingdom, merger control: Enterprise Act 2002, as amended by the DMCC Act 2024** (Competition and Markets Authority \(CMA\); voluntary; completion need not wait). The seller is in the United Kingdom. Trigger: The target's UK turnover is at least £100 million; or the businesses together supply at least 25% of a good or service in the UK \(or a region\), the merger increases it, and one has UK turnover of at least £10 million; or one supplies at least 33% and has UK turnover over £350 million. Clock: phase 1: 40 working days from the CMA launches its formal investigation; phase 2, if referred: 24 weeks from the phase 2 reference; phase 2 extension, special circumstances: 8 weeks from the end of phase 2. Voluntary: the parties need not tell the CMA, but the CMA says there are significant benefits to telling it before completion where the businesses overlap. A safe harbour removes the share of supply test where each party's UK turnover is under £10 million. Source: https://www.gov.uk/government/publications/mergers-how-they-are-investigated/mergers-how-they-are-investigated, https://assets.publishing.service.gov.uk/media/64464da7529eda00123b02c1/annex\_3-reforms\_to\_merger\_control.pdf (read 11 Dec 2026).
- **United Kingdom, staff consultation: TUPE 2006 regulation 13; Information and Consultation of Employees Regulations 2004** (employee representatives; mandatory where triggered; whether completion must wait: a person checks). The seller is in the United Kingdom. Trigger: On a transfer of a business or part of it: inform the affected staff's representatives long enough before the transfer to allow consultation, and consult them with a view to seeking their agreement to any measures planned. A company with an agreement under the 2004 Regulations informs and consults under its terms. Whether TUPE reaches this deal turns on its structure, which General Counsel decides. Source: https://www.legislation.gov.uk/uksi/2006/246/regulation/13 (read 11 Dec 2026).
- **Singapore, merger control: Competition Act 2004 section 54** (Competition and Consumer Commission of Singapore \(CCS\); voluntary; completion need not wait). The buyer is in Singapore: listed in case the target also sells there, which a person checks. Trigger: Indicators only: the merged firm would have a market share of 40% or more, or 20% to 40% where the three largest firms together hold 70% or more. Clock: phase 1: 30 working days from a complete Form M1 is received \(25 on the streamlined track\); phase 1 extension: 20 working days from the end of phase 1; phase 2, if opened: 100 working days from a complete Form M2 is received. Singapore has no statutory filing thresholds; parties are generally encouraged to notify before completion. Source: https://www.ccs.gov.sg/get-in-touch/for-businesses/notify-a-merger/merger-notification-procedures/, https://gpg-pdf.chambers.com/Doing-Business-In-2026/946/ (read 11 Dec 2026).
- **Sensitive sector named:** cryptography in it document 2145e8fb.
- **Sensitive sector named:** artificial intelligence in finance document 5733827c, commercial document 6508799f.
- **Sensitive sector named:** data infrastructure in value document d8356867.

**Deal-stopping questions for the seller**

- What was each group company's turnover, and the value of its assets, in its own country in the last financial year, and the group's turnover by country? Merger control thresholds turn on these figures.
- The data room names cryptography work \(it document 2145e8fb\). Which group companies carry it on, in which countries, and for which customers \(government, defence or critical infrastructure\)?
- The data room names artificial intelligence work \(finance document 5733827c and commercial document 6508799f\). Which group companies carry it on, in which countries, and for which customers \(government, defence or critical infrastructure\)?
- The data room names data infrastructure work \(value document d8356867\). Which group companies carry it on, in which countries, and for which customers \(government, defence or critical infrastructure\)?
- Which group companies have a works council, a recognised trade union, a collective agreement or a European Works Council? Please list them by country. This check's word list found none in the data room, and other wording can be missed.

## Questions and answers with the seller (code, not AI)

- Code builds the request list, reads the seller's answers from the Q&A export, and asks follow-ups for answers that are missing, declined or point to a document not in the data room, up to three rounds. It says only what kind of answer came back; each workstream lead reads the answers.

- **deal-stopping checks** (legal): asked 7, answered 0, flagged 0, not answered or declined 0, withdrawn 0, open 7.
- **encryption** (it): asked 5, answered 0, flagged 0, not answered or declined 1, withdrawn 0, open 5.
- **known exploited flaws** (it): asked 4, answered 0, flagged 0, not answered or declined 0, withdrawn 0, open 4.
- **shadow AI** (it): asked 5, answered 1, flagged 0, not answered or declined 2, withdrawn 0, open 4.
- **culture** (change): asked 4, answered 1, flagged 0, not answered or declined 0, withdrawn 0, open 3.
- **key people** (hr): asked 3, answered 0, flagged 0, not answered or declined 1, withdrawn 0, open 3.
- **where an AI system came from** (it): asked 2, answered 0, flagged 0, not answered or declined 0, withdrawn 0, open 2.
- **patching** (it): asked 1, answered 0, flagged 0, not answered or declined 0, withdrawn 0, open 1.
- **personal data crossing borders** (compliance): asked 1, answered 0, flagged 0, not answered or declined 0, withdrawn 0, open 1.

**Open questions for the seller, by clean team**

- *change*
  - QA-5b5737 (round 1): How is performance measured and rewarded, and how is that communicated to staff?
  - QA-46db1d (round 1): What do the most recent staff surveys show, in aggregate, about engagement and how well staff understand the business's priorities?
  - QA-a03aa1 (round 1): Which ways of working would staff most want kept after a change of ownership?
- *compliance*
  - QA-0f5525 (round 1): Is the recipient of the data held in the United States \(compliance document 90af007d\) certified under the EU-US Data Privacy Framework and its UK Extension? If not, which safeguard covers it? Please share it and its transfer risk assessment.
- *hr*
  - QA-68aabb (round 1): What retention arrangements, notice periods and change-of-control terms apply to people in those roles? For the HR clean team only.
  - QA-ec88a4 (round 1): How many people in those roles have resigned or given notice in the last twelve months, in aggregate?
  - QA-4ab966.2 (round 2): Follow-up \(round 2\) to QA-4ab966: it points to the data room without naming a document. Which roles are critical to keeping customers, running key technology and meeting regulatory duties? Roles only here; names go to the HR clean team. Please answer in full, or name the document in the data room that answers it.
- *it*
  - QA-bf8c2e (round 1): Are customer-facing decisions being influenced by unverified AI-generated outputs?
  - QA-18c95f (round 1): Are customers, employees, competitors or regulators asserting any claims based on AI-enabled decisions or disclosures?
  - QA-1b4eb9 (round 1): Do any of the company's systems run software with a flaw on CISA's Known Exploited Vulnerabilities catalogue that is not yet fixed? Please share the latest scan and the patch record for the last twelve months.
  - QA-d3ea85 (round 1): How quickly are high-risk and critical security updates installed, against the 14 days Cyber Essentials sets, and how many were late in the last twelve months?
  - QA-4c006e (round 1): Which systems run software its maker no longer supports, which of them can be reached from the internet, and when will each be replaced?
  - QA-2003a1 (round 1): Has any system been breached through an unpatched flaw in the last three years? Please share the incident reports.
  - QA-80167a (round 1): Who supplies it, which model it is and under what licence or terms it is used: the data room does not say, for FINANCE-5 \(AI and cloud spend more than doubled\); COMMERCIAL-4 \(Contracts promise 90% forecast accuracy from the AI engine\); COMPLIANCE-2 \(No data protection impact assessment for the chatbot\); COMPLIANCE-3 \(Customers are told when they are talking to the chatbot\)
  - QA-a88158 (round 1): Who supplies it and under what licence or terms it is used: the data room does not say, for TECH-4 \(Chatbot replies reach customers with no human review\)
  - QA-df06af (round 1): Is there a documented plan to move to post-quantum cryptography, with dates against the NCSC milestones \(discovery and an initial plan by 2028, the highest-priority moves by 2031 and all systems, services and products by 2035\)?
  - QA-84ddfa (round 1): RSA \(it document 2145e8fb\): which systems use it, what data does each protect, is any of it hardcoded or tied to hardware, and when will each move to a replacement? NIST deprecates it after 2030 and disallows it after 2035.
  - QA-557e1f (round 1): Which suppliers provide or manage encryption for the company's systems, and which of their products will be ready for post-quantum cryptography before the end of 2030?
  - QA-ff1014 (round 1): Which data must stay confidential beyond 2030, and how is it encrypted in transit and at rest?
  - QA-4b99f2 (round 1): The security work it document 3b85f46f and it document a8d81e9f describe as open, late or out of support: which systems does it affect, are any of them reachable from the internet, how long has each item been open, and when will each be closed?
  - QA-4e5218.2 (round 2): Follow-up \(round 2\) to QA-4e5218: no answer was given. Has proprietary code been used in, or generated by, third-party systems? Please answer in full, or name the document in the data room that answers it.
  - QA-cef77a.2 (round 2): Follow-up \(round 2\) to QA-cef77a: the seller declined to answer. Is there an inventory of where the company uses encryption \(a cryptographic bill of materials\)? If so, how complete is it, and who keeps it current? Please answer in full, or name the document in the data room that answers it.
  - QA-fcec4d.2 (round 2): Follow-up \(round 2\) to QA-fcec4d: it points to 1 document\(s\) not in the data room. Are existing insurance programmes designed to respond to AI-related failures? Please share the relevant policy wording. Please answer in full, or name the document in the data room that answers it.
- *legal*
  - QA-c7a03d (round 1): Please give each group company's turnover and asset value in its own country, and the group's turnover by country, for the last financial year.
  - QA-fc4825 (round 1): Which group companies work in defence, dual-use goods, artificial intelligence, cryptography, semiconductors or computing hardware, quantum technologies, satellites and space, robotics, synthetic biology, advanced materials, energy, civil nuclear, communications, data infrastructure, transport, health, water, food, media, critical minerals or financial infrastructure, or supply a government or the emergency services?
  - QA-b84220 (round 1): Which group companies have a works council, a recognised trade union, a collective agreement or a European Works Council, and what must each be told or asked before a sale?
  - QA-146d9c (round 1): Has any group company been notified to, reviewed by or contacted by a merger control or investment screening authority in the last five years? Please share the decisions.
  - QA-afacb3 (round 1): The data room names cryptography work \(it document 2145e8fb\). Which group companies carry it on, in which countries, and for which customers \(government, defence or critical infrastructure\)?
  - QA-f4ceed (round 1): The data room names artificial intelligence work \(finance document 5733827c and commercial document 6508799f\). Which group companies carry it on, in which countries, and for which customers \(government, defence or critical infrastructure\)?
  - QA-c0e43c (round 1): The data room names data infrastructure work \(value document d8356867\). Which group companies carry it on, in which countries, and for which customers \(government, defence or critical infrastructure\)?

## Data room shield (code, not AI)

- **Documents fingerprinted:** 20 (SHA-256 of each document as the data room served it). Keep this run's fingerprints as the baseline for the next run.
- **Compared with an earlier run:** no baseline given: this run becomes the first review
- **Changed since first reviewed:** none
- **Removed since first reviewed:** none
- **Added since first reviewed:** none
- **Withheld from the agents (text that tries to instruct the AI, or a file not read: unsafe, or a type the reader does not check):** none
- **Text a person would not see on the page (the agents read only the visible text):** none

## Value tracking (value agent)

- **What the agent read:** value/deal\_value\_case.txt
- Each benefit, target and due date is quoted from the deal value case. A status appears only where an integration status report quotes it; otherwise it is not yet reported. Where two reports disagree, both are shown and a person decides.
- **Money, in plain English:** The deal promised £1.6m a year. No report gives money delivered yet. Only sums quoted from the documents are added up.

- **Cross-selling to grocery clients**: Sell the forecasting engine to 10 of the buyer's grocery clients, worth £1,200,000 a year in new revenue, due 31 December 2027. Status: not yet reported. Target source: value/deal\_value\_case.txt: "sell the forecasting engine to 10 of the buyer's grocery clients by 31 December 2027, worth £1,200,000 a year in new revenue"
- **Cloud hosting saving**: Save £400,000 a year by moving cloud hosting onto the buyer's contract, due 30 September 2027. Status: not yet reported. Target source: value/deal\_value\_case.txt: "save £400,000 a year by moving cloud hosting onto the buyer's contract by 30 September 2027"
- **Customer retention**: Keep at least 21 of the 23 customer contracts in place, due 31 March 2028. Status: not yet reported. Target source: value/deal\_value\_case.txt: "keep at least 21 of the 23 customer contracts in place until 31 March 2028"

**Handover to business as usual: what each proposed owner takes on**

- General Counsel: 4 open item(s), 2 high, top score 9 (LEGAL-1, LEGAL-2, LEGAL-3, LEGAL-4)
- CTO: 4 open item(s), 2 high, top score 6 (TECH-1, TECH-2, TECH-4, TECH-3)
- CFO: 4 open item(s), 1 high, top score 6 (FINANCE-1, FINANCE-4, FINANCE-3, FINANCE-5)
- HR Director: 4 open item(s), 0 high, top score 6 (HR-1, HR-3, HR-2, HR-4)
- Steering committee: 1 open item(s), 0 high, top score 6 (FINANCE-2)
- Chief Commercial Officer: 3 open item(s), 0 high, top score 4 (COMMERCIAL-3, COMMERCIAL-4, COMMERCIAL-2)
- Chief Compliance Officer: 2 open item(s), 0 high, top score 4 (COMPLIANCE-1, COMPLIANCE-2)
- Head of Tax: 1 open item(s), 0 high, top score 2 (TAX-2)

**For the reviewer:** 0 rejected item(s), 0 flag(s) from the value agent.

## Deal type, TSA exits and forecasts (code, from the deal team's terms)

- **Deal type:** Acquisition (buy side), share purchase. The buyer takes control of the target. On the UK test, a company is a subsidiary of a holder of a majority of its voting rights.
- **Integration approach:** symbiosis. Strong interdependence, but the target's capabilities need freedom to be kept: neither side dominates the combined business.
- **Value forecast:** The plan is £1.6m a year. Tested against published benchmarks, the downside is £300,000 a year, so £1.3m a year is at stake. Forecast, not fact: a person decides.
- **Close-date forecast:** standard review ends 2027-02-22, or 2027-06-07 if every extra phase runs, set by National Security and Investment Act 2021 \(United Kingdom\). Only if each rule is triggered, which General Counsel decides. Counted from the planned filing date, as if the review clock started that day, in working days, weeks or months as each rule book gives them. The authority can decide sooner. Time before a clock starts \(such as waiting for a filing to be accepted\) and bank holidays are not counted, so real dates can run later. Forecast, not fact: a person decides.
- **TSA:** Deloitte \(2024\) gives 6 to 12 months as usual for a strategic buyer.
- **Question (staff \(UK\)):** Acas says TUPE is not likely to apply to a transfer of shares only: the employer stays the same. General Counsel confirms for this deal.
- **Question (contracts):** Which contracts let the other party end or change them on a change of control? \(The legal agent's findings list those it found.\)

**Ranked changes for a person to decide**

1. Re-test the Cross-selling to grocery clients target: £1.2m a year is at stake because revenue benefits are often missed.
2. Re-test the Cloud hosting saving target: £100,000 a year is at stake because cost savings are often overestimated.
3. Plan completion around the longest clearance, National Security and Investment Act 2021 \(United Kingdom\): its standard review ends 2027-02-22, or 2027-06-07 if every extra phase runs \(forecast\).
