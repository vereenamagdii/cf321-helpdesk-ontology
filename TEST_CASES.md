# Test cases

Every case below is run against the ontology in `ontology/SmartITHelpDesk.owl` with
HermiT. "Expected" is what the ontology entails; "Actual" is what the app showed when
the case was run. Nothing in the app decides a team or a priority on its own, so a
failure here is a failure of the ontology or of the rule loading, not of the UI.

The brief asks for at least one **fact-change** case: TC2 and TC3 change one asserted
fact on an existing ticket and show the inferences move with it.

| # | Scenario | Facts asserted (input) | Expected inferences | Actual | Result |
| --- | --- | --- | --- | --- | --- |
| TC1 | Submit a WiFi ticket on the Network service as a student | `hasIssueType WiFi_Issue`, `hasAffectedService Network_Service`, `reportedBy Student_01`, `ticketStatus "Open"` | `assignedTo Network_Team` (property chain), `hasPriority Priority_High` (SWRL rule: Network is a critical service), classes `NetworkTicket`, `NetworkTeamTicket`, `NetworkIssueTicket`, `StudentTicket`, `OpenTicket`, `ActiveTicket`, `AssignedTicket`, `HighPriorityTicket` | Network Team, Priority High, and the classes listed | Pass |
| TC2 | **Fact change:** change only the affected service on the TC1 ticket to `Printing_Service` | same ticket, `hasAffectedService Printing_Service` | `assignedTo Hardware_Team`, `hasPriority Priority_Low`, class `PrintingTicket` added; `NetworkTeamTicket` and `NetworkTicket` gone; `NetworkIssueTicket` **stays**, because the issue type did not change | Hardware Team, Priority Low, Printing Ticket; Network Issue Ticket retained | Pass |
| TC3 | **Fact change:** set the TC1 ticket status to `In Progress` | `ticketStatus "In Progress"` | `OpenTicket` gone, `ActiveTicket` stays (it covers Open and In Progress) | Open Ticket removed, Active Ticket present | Pass |
| TC4 | Submit an email login issue as a staff member | `hasIssueType Email_Login_Issue`, `hasAffectedService Email_Service`, `reportedBy Staff_01` | `assignedTo Account_Team`, `hasPriority Priority_Medium` (Email is an important service), classes `EmailTicket`, `AccountTeamTicket`, `StaffTicket` | Account Team, Priority Medium, Email Ticket | Pass |
| TC5 | Submit a printer issue on the student portal | `hasIssueType Printer_Issue`, `hasAffectedService Portal_Service`, `reportedBy Student_01` | `assignedTo Account_Team`, `hasPriority Priority_High` (Portal is a critical service), classes `PortalTicket`, `AccountTeamTicket`, `HardwareIssueTicket`, `StudentTicket` | Account Team, Priority High, Portal Ticket and Hardware Issue Ticket | Pass |
| TC6 | Reasoner unavailable | stop Java, then submit a ticket | A reasoner error is shown on the page; no team and no priority is invented | Error shown, no verdict | Pass |
| TC7 | The ontology is read-only | run any number of tickets, then compare the `.owl` file hash | The file is byte-identical; tickets live in `data/tickets.json` | Hash unchanged | Pass |

## Why these are the right cases

- **TC1 and TC2 prove the project's claim.** Nothing in the code maps a service to a
  team. Only the service fact changed, and the team moved from Network to Hardware
  because the property chain `hasAffectedService o isSupportedBy -> assignedTo`
  re-derived it.
- **TC2 also shows open-world behaviour.** `NetworkIssueTicket` survives a service
  change because the issue type is still `WiFi_Issue`. The class is not wrong, it is
  incomplete - which is why the report discusses SHACL for real completeness checks.
- **TC5 is the cross-check.** The issue type is a *hardware* issue, but the ticket is
  assigned to the **Account** team, because the team comes from the affected service
  and the Portal service is supported by Account. If the app were guessing from the
  issue type it would say Hardware, so this case separates the two routes.
- **TC4 and TC5 differ only in which service is affected**, and the priority moves from
  Medium to High with it. That is the SWRL rule firing, not a stored value.
