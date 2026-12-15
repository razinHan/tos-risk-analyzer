"""The Auditor's risk rubric: a carefully defined set of written rules.

Three levels, matched to CLAUDETTE's fairness grades so they can be checked against experts:
  High   ~ clearly unfair       removes a right or remedy, or lets the provider act against
                                the user with no reason, notice or way to object
  Medium ~ potentially unfair   gives the provider broad discretion, but with some limit,
                                notice, stated reason or exception
  Low    ~ clearly fair         common practice with balanced conditions; worth knowing

Each category has its own rule for each level. Version 2 (9 Dec 2026) follows the grading
criteria in Lippi et al. (2019) for the nine CLAUDETTE categories, after the first GitHub run
showed version 1 was stricter than the experts (e.g. it graded data-loss exclusions High,
which the experts grade potentially unfair). The three privacy extras follow ToS;DR's cases.
Every rule has an id (e.g. "ter.high") that the Auditor must cite, so each risk level
in the report can be traced to a written rule.
"""
from __future__ import annotations

LEVELS = ("High", "Medium", "Low")
LEVEL_TO_CLAUDETTE = {"High": "clearly_unfair", "Medium": "potentially_unfair", "Low": "clearly_fair"}

GENERAL = {
    "High": "Removes a legal right or remedy, or lets the provider act against the user with no reason, no notice and no way to object.",
    "Medium": "Gives the provider broad discretion, but with some limit, notice, stated reason or exception.",
    "Low": "Common practice with balanced conditions; worth knowing but not harmful.",
}

RULES: dict[str, dict[str, str]] = {
    # The nine CLAUDETTE categories follow the paper's grading criteria (Lippi et al., 2019).
    # Where the experts never use a level, the rule says so, and the Auditor is told not to pick it.
    "a": {
        "High": "Arbitration takes place away from the user's home country or state, or the arbitrator decides by discretion rather than by law.",
        "Medium": "Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver).",
        "Low": "Arbitration is fully optional for the user.",
    },
    "ch": {
        "High": "Not used: CLAUDETTE's experts always grade unilateral change as potentially unfair (choose Medium).",
        "Medium": "The provider can change the terms or the service on its own, with or without notice.",
        "Low": "Not used: choose Medium.",
    },
    "cr": {
        "High": "Content can be removed at the provider's full discretion, or at any time for any or no reason, or without notice or a chance to retrieve it.",
        "Medium": "The clause states conditions for removing content (for example breaking the law or the rules).",
        "Low": "Removal follows stated rules, with notice and a way to get the content back.",
    },
    "j": {
        "High": "Court cases must be held away from where the user lives (another city or country).",
        "Medium": "The provider's courts are named but the user may also sue where they live, or the clause is unclear about it.",
        "Low": "Users can bring court cases where they live.",
    },
    "law": {
        "High": "Rarely used: a foreign law is chosen and the clause explicitly removes the user's own consumer protection.",
        "Medium": "Any law other than the user's own country's law applies (the usual case).",
        "Low": "The law of the user's country of residence applies.",
    },
    "ltd": {
        "High": "Liability is excluded or limited even for physical injury, intentional damage or gross negligence.",
        "Medium": "Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'.",
        "Low": "The clause explicitly keeps the liabilities the law does not allow to be excluded.",
    },
    "ter": {
        "High": "The account or service can be suspended or ended at any time, or for any or no reason, or without notice.",
        "Medium": "The clause states specific reasons for ending the account (for example breaking the terms), with notice.",
        "Low": "Ending the account needs notice and a reason, and users can export their data.",
    },
    "use": {
        "High": "Not used: CLAUDETTE's experts always grade contract by using as potentially unfair (choose Medium).",
        "Medium": "Using or accessing the service counts as accepting the terms.",
        "Low": "Not used: choose Medium.",
    },
    "pinc": {
        "High": "Accepting the terms also counts as consent to broad data uses, such as sharing or advertising.",
        "Medium": "Accepting the terms also counts as accepting the privacy policy.",
        "Low": "The privacy policy is only referred to; consent is asked for separately.",
    },
    # Privacy extras (not in CLAUDETTE): adapted from ToS;DR's cases.
    "data_sharing": {
        "High": "Personal data can be sold or shared with advertisers or third parties without a way to opt out.",
        "Medium": "Data is shared with partners or affiliates for stated purposes, or with an opt-out.",
        "Low": "Data goes only to service providers working for the company, under contract.",
    },
    "tracking": {
        "High": "Activity is tracked across other sites or apps, or precise location is collected, to profile users for ads without an opt-out.",
        "Medium": "Tracking or profiling for ads, with settings or an opt-out.",
        "Low": "Only cookies needed for the service to work.",
    },
    "content_license": {
        "High": "Users grant a perpetual, irrevocable or sublicensable licence that survives deletion, or lets their content be used in ads without pay.",
        "Medium": "A broad worldwide licence that ends when the content or account is deleted.",
        "Low": "A licence limited to running the service.",
    },
}


def rule_id(category: str, level: str) -> str:
    return f"{category}.{level.lower()}"


def rule_text(rid: str) -> str:
    category, level = rid.split(".", 1)
    return RULES.get(category, GENERAL).get(level.capitalize(), GENERAL.get(level.capitalize(), ""))


def describe(category: str) -> str:
    """The rubric for one category, as the Auditor sees it."""
    rules = RULES.get(category, GENERAL)
    return "\n".join(f"  {rule_id(category, level)} ({level}): {rules[level]}" for level in LEVELS)


def as_markdown_table() -> str:
    """The whole rubric as a Markdown table."""
    from .taxonomy import BY_ID

    lines = ["| Category | High | Medium | Low |", "|---|---|---|---|"]
    for cid, rules in RULES.items():
        lines.append(f"| {BY_ID[cid].name} | {rules['High']} | {rules['Medium']} | {rules['Low']} |")
    return "\n".join(lines)
