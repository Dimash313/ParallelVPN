# Parallel Core strategy

The founder approved the strategic direction on 2026-12-04 under D16.
Cycle 054 records that decision. Detailed normative contracts, implementation,
procurement, staging and release each require their own approvals.
[Decision and assignment #162](https://github.com/Dimash313/ParallelVPN/issues/162) · [Decision register](../STATE.md)

## Architecture and ownership

**Business Core** is the existing architectural authority for Identity, Lifecycle,
Billing, Acquisition and related business policies. It owns the account, entitlement,
quota and device policy, ledger and policy decisions. The **Network Core**, called
Parallel Core, is the future logical boundary for applying authorized network
policy and reporting verified network observations through the provider adapter.
The provider remains the source of authoritative network-side usage and supported
registration observations under the current contracts. Missing evidence stays unknown.

The future **Control Plane** coordinates authorization, configuration and network
decisions within the responsible owner's scope. The **Data Plane** carries
authorized connections and applies the approved controls. Measure control-plane
availability, new connection availability and continuity of existing sessions
separately. The provider and production topology remain open decisions.

Keep the existing modular monolith and provider adapter. Give each responsibility
one owner and keep dependencies acyclic. Use versioned interfaces and compatible
policy/configuration changes so components can be updated independently. Define
degraded behavior, handling for unsupported versions and recovery evidence before
integration. Require measured benefit for scale-out or a service split. Add
components when there is a concrete responsibility to implement and verify.
[Architecture](ARCHITECTURE.md)

The baseline has a synthetic `/healthz` process liveness endpoint, a finite
offline worker self-check and offline fixtures. Engineering tests and API smokes
establish synthetic behavior. Production network availability, throughput,
continuity and compatibility need separate evidence.
[Current BASE CI](https://github.com/Dimash313/ParallelVPN/actions/runs/47373355836)

## Logical responsibilities

| Area | Responsibility |
|---|---|
| Mesh | Lawful connectivity reliability, network resource capacity and availability, maintenance and recovery. Own network decisions within approved policy. Distinguish new connection availability from continuity of existing sessions. |
| Flow | Fair use of queues and resources, latency under load, capacity and efficiency. Use technical measurements without inspecting traffic contents. |
| Shield | Optional, user-managed domain-category protection covering malware, phishing, trackers, ads and sensitive-content categories. Assess privacy-preserving DNS, list licensing and provenance, and update and recovery behavior. Report supported outcomes within the tested scope. Universal filtering and leakage prevention remain unverified. |
| Predict | Start with statistics from aggregate technical signals. Produce recommendations and evaluate quality, errors and benefit before considering separately approved bounded automation. |
| Twin | Run isolated, repeatable load, failure, cost and configuration evaluations. Calibrate against measured evidence and document where the model is reliable. |
| Guardian | Security governance, least privilege, integrity, secrets, isolation, audit, incident response, backup and restoration. Constrain permissions across all phases. |

Reuse aggregate telemetry across these areas. Predict recommends, Mesh owns
network decisions, Guardian constrains permissions, and Twin evaluates changes
in isolation. Reuse the existing account, entitlement, ledger and policy
mechanisms under their designated owners.

## Product scope

- Keep the Telegram-first product and the existing monochrome, minimalist identity.
- Improve performance for all users. Prioritize Automatic and Standard.
  Additional profiles require measured benefit and verified behavior. Gaming
  Mode and gaming tariffs are outside the approved scope.
- The strategic goal is to include optional Shield in all paid tariffs,
  independently of connection profile, conditional on verified technical and
  economic feasibility. Customer availability and commercial terms still
  require approval.
- Defer own clients until evidence demonstrates a material third-party client
  limitation and a separate decision authorizes that work. Future reuse across
  separate brands requires data, permission and resource isolation and
  independent business policies. Multi-brand implementation, schema and tenant
  abstractions are deferred.

## Cross-cutting requirements

| Requirement | Evidence expected |
|---|---|
| Performance Regression Gate | Compare reproducible baseline and candidate measurements under matched environments, workload, versions and measurement windows. Report variability and uncertainty. Reject substantial confirmed degradation or missing mandatory evidence. Define safe rollback and quantify unacceptable regression after baselines exist. |
| Infrastructure Cost Efficiency | Track throughput per dollar, cost per served TB and cost per active user alongside CPU, RAM, traffic, cost of meeting the SLO and total cost of ownership (TCO). Scale only where measurements justify the added cost. |
| Client Compatibility Lab | Record client version, OS, mode and test environment. Compare baseline and post-update privacy, DNS and failure outcomes. Classify each capability as server-side, client-dependent, own-client-required or unknown. Limit compatibility claims to verified conditions. |
| Safe Deployment & Recovery | Require approved staged changes, validation, constrained rollback, isolation and restore rehearsal. Automatic rollback must preserve required access-control, security and data guarantees. |
| User Experience Quality | Track connection success and setup time, throughput, loaded latency at p50/p95/p99, packet loss, long-session stability and recovery. Minimize and aggregate technical data. Browsing history and traffic contents are excluded. Actual collection requires separate approval. |
| Architecture Complexity Control | Record the need, measured or testable benefit, alternatives, tradeoffs, owner and removal criteria before adding complexity. Keep abstractions tied to concrete responsibilities and tested behavior. |

Security, operational readiness, testing and recovery apply throughout the plan.
Every first-release requirement in these areas must be met before G10.
Guardian II adds later improvements within the same obligations.

## Continuity under partial failure

Continuity for existing authorized connections is a strategic goal. Under
P-LIFE v0.3, new provider-dependent activation, access issuance and device
admission fail closed when missing or stale evidence prevents a required check.
Existing connection outcomes stay unknown without verification. Bounded
continuity for existing authorized connections requires a separately reviewed
versioned contract and verified provider capability before affected integration.
[P-LIFE LIFE-02](contracts/P-LIFE.md#life-02--renewal-periods-and-usage) · [Roadmap gates](ROADMAP.md)

| Cases for future acceptance | Evidence needed |
|---|---|
| Subscription expiry, quota exhaustion and revocation | Test each authority change during partial failure. Confirm Business Core's decision, the provider's observed enforcement and the approved stop conditions for existing access. |
| Unknown or stale evidence, conflicting observations | Check that new access is denied when required evidence is missing. Verify whether an already-authorized connection qualifies under a future policy and how disagreement is handled without granting fresh authority. |
| Partial failure, recovery and reconciliation | Separate control-plane failure from network behavior. Verify actual connection outcomes, recovery, and reconciliation of authority and usage before resuming normal operation. |
| Clock and accounting uncertainty | Exercise ambiguous deadlines and usage, including recovery with conflicting observations. Define when continuity must stop and how outstanding exposure is accounted for. |

Approve the maximum permitted exposure and explicit stop conditions before
adopting a continuity policy. No grace duration is assigned here. Indefinite
or unauthorized access is prohibited.

## Candidate indicators and objectives

The CTO's candidate SLIs (measures) and SLOs (targets) below are for review.
Thresholds remain unapproved. Measurements and uncertainty must be recorded
before setting commitments.

| Candidate measure | Scope and interpretation |
|---|---|
| Network availability of 99.9% over 30 days | For a time-based SLI, divide available eligible observation time by total eligible observation time. The illustrative unavailability budget is 43m12s. Verify with independent user-perspective observations and report missing observations separately. |
| Valid test connection success of at least 99% | Divide confirmed successes by all valid attempts in the defined matrix. Define test eligibility in advance and retain failed outcomes in the denominator. |
| Failure detection p95 at most 30s and service availability restoration p95 at most 60s | Apply only to defined failure scenarios. Measure elapsed time from the scenario start to detection and to independently observed service restoration. Report sample sizes, undetected failures and unrestored runs. |
| Zero observed DNS leaks in a defined matrix | Report the tested combinations and observations. The result applies only to those combinations. |

Define scenario, region, versions, client/mode, denominators, planned exclusions,
and repeatability and uncertainty in advance. Report control-plane availability
and existing-session continuity separately. Track throughput, connection setup
latency, loaded p50/p95/p99, loss and long-session survival as separate measures.
Recovery point and time objectives (RPO/RTO) require future approval and restore evidence.

## Cost model

Illustrative planning assumes $0 incremental local server cost only if existing
resources suffice. A separate example uses four servers at $20 each per month
plus $25/month overhead. A 15% reserve on $105 gives $120.75/month. Quotes,
capacity and expenditure require separate evidence and approval. Future TCO must
include actual transfer, licensing, taxes, backups, engineering and operational
labor, and failure headroom. Report forecasts separately from measured cost
and capacity. Paid resources require separate founder approval.

## Roadmap and phase evidence

The ranges guide sequencing. Exit evidence and applicable approvals govern
progress, and phases may extend beyond 200. The main product plan, I1 followed
by L1, and mandatory P08 Acquisition stay on the existing roadmap. Resume
main product work after this documentation integration. Strategic expansion
requires later explicit CTO assignments and applicable approvals.
[Roadmap](ROADMAP.md) · [I1 gate](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373985345)

**Before cycle 100**, prioritize minimal ownership and interface decisions,
provider capability and legal evidence, and a versioned P-LIFE continuity
proposal and review before affected integration. Specify quota, device and
revocation authority, privacy-minimized observability, versioned policy and
configuration compatibility, and recovery evidence. General I1 preparation
is closed. I1 runtime and schema remain gated by #35, including I1-GATE-01 and
TIME. L1 follows reviewed I1 integration and separate scope approval.

| Directional cycles | Phase | Dependencies and exit evidence |
|---|---|---|
| 054–100 | Main foundation | Follow the existing product order and gates. Record the ownership/interface decisions, capability and legal evidence, continuity review status and other prerequisites above. |
| 101–110 | Core Foundation | After applicable foundation approvals, review the minimal versioned boundary. Demonstrate compatibility, safe degraded states and configuration recovery through scoped tests. |
| 111–125 | Mesh I | Require verified provider capability and any continuity contract needed for the scope. Demonstrate separate new-connection and existing-session outcomes and tested recovery in approved scenarios. |
| 126–140 | Flow I | Start from measured Mesh baselines. Demonstrate fairness, capacity and loaded-latency outcomes under matched loads, with cost and regression evidence. |
| 141–155 | Shield I | Require verified list rights, update/recovery, DNS privacy and client capability, and economic feasibility. Demonstrate optional user control and documented filtering limits. |
| 156–170 | Mesh II + Twin | Use measured network baselines to calibrate an isolated model. Verify load, failure, configuration and cost scenarios and document where predictions diverge from observations. |
| 171–180 | Predict I | Require approved aggregate telemetry and repeatable evaluation. Verify recommendation quality, failure modes and measured benefit without granting operational decision authority. |
| 181–190 | Guardian II | Build on the security and operational controls required in earlier phases. Demonstrate approved improvements with isolation, permission, incident, backup and restore evidence. |
| 191–200+ | Core Integration | Verify version compatibility, ownership, cost and performance, end-to-end recovery and all applicable gate evidence. Require formal independent specialist sign-off and explicit founder release where applicable. |

Machine learning, native clients, production multi-brand support, advanced
automation, extra profiles and costly scale stay deferred until evidence
justifies them and the work is separately approved.

## Risks and approval gates

| Risk | Mitigation and acceptance evidence |
|---|---|
| Access, quota or revocation inconsistency | Verify policy authority and the continuity cases above, including stop bounds and usage reconciliation. |
| Provider or client limitations | Keep unknown outcomes visible. Require capability and compatibility evidence for each supported claim. |
| Cascading automation | Keep recommendations separate from network decisions. Require approval, permission bounds and failure recovery before automation. |
| Privacy or overcollection | Verify aggregate minimization, list provenance, isolation and policy compliance. Approve data handling and retention before collection. |
| Cost overruns | Measure headroom and full TCO. Require an approved cost and capacity decision before spending or scaling. |
| False confidence from CI | Cite synthetic and measured operational evidence separately. Require approved staging, restore and independent review evidence for release. |
| Complexity and dependency cycles | Review dependency direction, ownership, compatible updates and removal criteria. Require measured benefit before splitting or scaling components. |

The existing [P-ID v0.4](contracts/P-ID.md), [P-LIFE v0.3](contracts/P-LIFE.md),
[P-PAY v0.2](contracts/P-PAY.md), [P-DATA v0.2](contracts/P-DATA.md) and
[P-ACQ v0.1](contracts/P-ACQ.md) decisions and approval requirements still
apply. The 105 earlier product acceptance scenarios remain unestablished.
The 51 Acquisition cases remain planned and unrun. Actual data, consent and
dispatch, operator/legal, commerce, provider, staging and release gates
remain in force. Formal authorized independent specialist review remains
separate from scoped technical review. This decision authorizes strategic
documentation. Operational routing, deployment, live traffic and real
network probes require separate approval.
[Engineering rules](../AGENTS.md) · [Release gates](ROADMAP.md)
