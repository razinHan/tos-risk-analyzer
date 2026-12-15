"""The red-flag categories the system looks for.

Nine categories come from the CLAUDETTE annotation scheme (Lippi et al., 2019; Drawzeski
et al., 2021). Their ids match the label columns of the Hugging Face dataset
`joelniklaus/online_terms_of_service`, so they can be measured against expert labels.

Three extra categories cover common privacy risks. No expert-labelled
ToS dataset tags them, so they are reported qualitatively (checked against ToS;DR), not
scored for accuracy.

Retrieval queries are written in the style of real ToS clauses rather than as questions.
A query that sounds like the clause it is hunting for sits closer to it in embedding space.
Edit or add queries freely; each change is something you can measure with eval/run_retrieval.py.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    id: str
    name: str
    measured: bool  # True = has expert labels (CLAUDETTE); False = qualitative only
    definition: str
    queries: tuple[str, ...]


CATEGORIES: tuple[Category, ...] = (
    Category(
        "a", "Arbitration", True,
        "Disputes must be settled by an arbitrator instead of a court, often with class actions or jury trials waived.",
        (
            "Any dispute will be resolved by final and binding arbitration rather than in court.",
            "You waive your right to a jury trial and to participate in a class action lawsuit.",
            "Disputes shall be settled by an arbitrator under the rules of an arbitration association.",
        ),
    ),
    Category(
        "ch", "Unilateral change", True,
        "The provider can change the terms or the service whenever it wants, sometimes without notice.",
        (
            "We may modify or update these Terms at any time and changes take effect when posted.",
            "We reserve the right to change, suspend or discontinue any part of the service at any time without notice.",
            "Your continued use of the service after changes means you accept the revised terms.",
        ),
    ),
    Category(
        "cr", "Content removal", True,
        "The provider can delete or change what the user posted, at its discretion or without giving a reason.",
        (
            "We may remove or delete any content you post at our sole discretion without notice.",
            "We reserve the right to refuse, edit or take down user content for any reason.",
            "We have no obligation to store or back up your content and may delete it at any time.",
            "We may refuse or remove content that violates applicable law or our terms and policies.",
            "We may disable access to or take down material reported as infringing.",
        ),
    ),
    Category(
        "j", "Jurisdiction", True,
        "Legal disputes must be brought in courts chosen by the provider, usually far from where the user lives.",
        (
            "You agree to submit to the exclusive jurisdiction of the courts located in the county of the company.",
            "Any legal action must be brought exclusively in the state or federal courts of a specific location.",
            "The venue for any claim or dispute shall be the courts of the provider's home city.",
        ),
    ),
    Category(
        "law", "Choice of law", True,
        "The contract is governed by a law chosen by the provider rather than the law of the user's country.",
        (
            "These Terms are governed by and construed in accordance with the laws of the State of California.",
            "This agreement shall be governed by the laws of a specific country without regard to conflict of law principles.",
            "The laws of the jurisdiction where the company is located will apply to any dispute.",
        ),
    ),
    Category(
        "ltd", "Limitation of liability", True,
        "The provider excludes or caps its responsibility for losses, damage, data loss or security failures.",
        (
            "To the maximum extent permitted by law we shall not be liable for any indirect, incidental or consequential damages.",
            "Our total liability to you shall not exceed the amount you paid us in the last twelve months.",
            "The service is provided as is without warranties and we are not responsible for any loss of data.",
            "We will not be liable for any loss of profits, revenue, goodwill or data, however arising.",
            "We disclaim all warranties, express or implied, including merchantability and fitness for a particular purpose.",
        ),
    ),
    Category(
        "ter", "Unilateral termination", True,
        "The provider can suspend or close the user's account or stop the service at any time, for any or no reason.",
        (
            "We may suspend or terminate your account at any time for any reason or no reason.",
            "We can stop providing all or part of the service to you at any time without notice.",
            "We may disable your access immediately if we believe at our sole discretion that you violated these terms.",
        ),
    ),
    Category(
        "use", "Contract by using", True,
        "The user is bound by the terms simply by visiting or using the service, without actively agreeing.",
        (
            "By accessing or using the service you agree to be bound by these Terms.",
            "If you do not agree to these terms you may not access or use the service.",
            "Your use of the website constitutes your acceptance of this agreement.",
        ),
    ),
    Category(
        "pinc", "Privacy included", True,
        "Accepting the terms also counts as consent to the privacy policy and how personal data is processed.",
        (
            "By using the service you consent to the collection and use of your information as described in our Privacy Policy.",
            "Our Privacy Policy is incorporated into and forms part of these Terms.",
            "You agree that we may process your personal data in accordance with our privacy policy.",
        ),
    ),
    # ---- qualitative extras from the Research Scope (no expert labels) ----
    Category(
        "data_sharing", "Sharing or selling personal data", False,
        "Personal data can be shared with or sold to advertisers, partners or new owners of the company.",
        (
            "We may share your personal information with third parties, partners and advertisers.",
            "If we are involved in a merger or acquisition your information may be sold or transferred.",
            "We disclose information to our affiliates, service providers and business partners.",
        ),
    ),
    Category(
        "tracking", "Tracking and profiling", False,
        "The service tracks activity, location or devices, often across other sites, to profile or target the user.",
        (
            "We use cookies, pixels and similar technologies to track your activity across websites and apps.",
            "We collect your precise location, device identifiers and browsing history.",
            "We use your information to build a profile and show you personalised advertising.",
        ),
    ),
    Category(
        "content_license", "Broad licence to your content", False,
        "The user grants the provider wide rights to use, copy or sell their photos, videos and posts.",
        (
            "You grant us a worldwide, royalty-free, sublicensable license to use, copy, modify and distribute your content.",
            "This license continues even after you delete your content or close your account.",
            "We may use your name, image and content in advertising without compensation to you.",
            "You grant us the right to store, host, copy, display and distribute your content to provide and improve the service.",
            "You retain ownership of your content but give us permission to use it.",
        ),
    ),
)

BY_ID = {c.id: c for c in CATEGORIES}
MEASURED_IDS = tuple(c.id for c in CATEGORIES if c.measured)


def get(category_ids: list[str] | None = None) -> list[Category]:
    if not category_ids:
        return list(CATEGORIES)
    unknown = set(category_ids) - BY_ID.keys()
    if unknown:
        raise KeyError(f"Unknown category id(s): {sorted(unknown)}. Valid: {sorted(BY_ID)}")
    return [BY_ID[i] for i in category_ids]
