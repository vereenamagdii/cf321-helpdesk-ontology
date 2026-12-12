# DL queries

Run these in Protégé 5.6.x: **Window > Tabs > DL Query**, with the HermiT reasoner
started (**Reasoner > Start reasoner**).

Prefix names with `:`. The default prefix in this ontology is the empty one
(`http://www.semanticweb.org/smartithelpdesk#`), so `:NetworkTicket` resolves and
`NetworkTicket` on its own may not.

| # | Query | What it returns |
| --- | --- | --- |
| 1 | `:HighPriorityTicket` | Every ticket HermiT inferred as high priority, i.e. every ticket whose affected service is a `CriticalService` (`Network_Service` or `Portal_Service`). |
| 2 | `:NetworkTeamTicket` | Every ticket assigned to `Network_Team`. No submitted ticket has `assignedTo` asserted, so this list is entirely inferred by the property chain. |
| 3 | `:AssignedTicket` | Every ticket with any support team - the sanity check that the chain fired at all. |
| 4 | `:CriticalService` | The services in the high tier: `Network_Service` and `Portal_Service`. Change a service's tier in the ontology and the priority of its tickets changes with it. |
| 5 | `:Ticket and hasAffectedService some :PrintingService` | The explicit form of query 2 written out instead of using the named class - shows the named classes are shorthand for exactly these axioms. |
| 6 | `:OpenTicket` | Tickets whose `ticketStatus` is `"Open"`. A literal data restriction rather than an object property, so it shows the data side of the model. |

## Reading the results

Turn on **Show inferences** in the DL Query tab. Without it you only see asserted
individuals, and for queries 1-3 that is nothing at all - which is the point: none of
the team or priority facts are asserted anywhere in the file.

`Ticket_101`, `Ticket_102` and `Ticket_103` are the sample tickets that ship with the
ontology. The app adds its own tickets at run time and never writes them back.
