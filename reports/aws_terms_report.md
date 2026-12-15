# Risk report: aws_terms

**Grade D.** The terms are uneven, with important issues. Based on 3 high-risk areas (Arbitration, Jurisdiction, Unilateral termination) and 5 medium-risk areas (Choice of law, Contract by using, Limitation of liability, Privacy included, Unilateral change).

Analysed 2026-12-12 19:17 with gemini-3.8-flash (3 agents, retrieval: hybrid(lexical+gemini), top 10 per category). 35 clauses found; 0 unverifiable quotes rejected.

| Category | Highest risk | Clauses |
|---|---|---|
| Arbitration | High | 11 |
| Jurisdiction | High | 4 |
| Unilateral termination | High | 3 |
| Choice of law | Medium | 1 |
| Contract by using | Medium | 2 |
| Limitation of liability | Medium | 8 |
| Privacy included | Medium | 1 |
| Unilateral change | Medium | 4 |
| Broad licence to your content | Low | 1 |

## [High] Unilateral termination (page 2, section "See What's Changed > 1. AWS Responsibilities")

> We may change or discontinue any of the Services from time to time.

**Warning:** The company can shut down the service completely at any moment, even if you did nothing wrong.

**What it means:** They have the right to stop offering any part of the service whenever they choose.

**What you can do:** Have a backup plan and store your files in another place in case the service suddenly shuts down.

**Why (ter.high):** The account or service can be suspended or ended at any time, or for any or no reason, or without notice. The clause allows the provider to 'discontinue any of the Services from time to time', permitting termination of services at any time without requiring user fault.

**Compared with expert-graded clauses:**
- E233 (Linkedin, experts: High): "We may change, suspend or discontinue any of our Services."
- E155 (Google, experts: High): "Google may also stop providing Services to you or add or create new limits to our Services at any time."
- E366 (Skype, experts: High): "(b) Skype reserves the right to withdraw or change the subscriptions at any time."

*Evidence check: quote found word for word in the document.*

## [High] Unilateral termination (page 4, section "See What's Changed > 1. AWS Responsibilities")

> We may terminate this Agreement for any reason by providing you at least 30 days’ advance notice.

**Warning:** The company can cancel your account for any reason with only 30 days of notice.

**What it means:** They do not need an excuse to drop you. They only have to give you a 30-day warning to close your contract.

**What you can do:** Download copies of your data regularly so you can move quickly if they cancel your account.

**Why (ter.high):** The account or service can be suspended or ended at any time, or for any or no reason, or without notice. AWS may terminate the agreement 'for any reason' upon 30 days' advance notice, allowing termination without cause.

**Compared with expert-graded clauses:**
- E341 (Skype, experts: Medium): "(h) on thirty (30) days notice if Skype decides to cease offering the Software to users in your jurisdiction generally."
- E339 (Skype, experts: Medium): "(f) in respect of a particular Product, on thirty (30) days notice if Skype decides to cease offering that Product;"
- E478 (Tinder, experts: Medium): "Tinder may terminate your account at any time without notice if it believes that you have violated this Agreement."

*Evidence check: quote found word for word in the document.*

## [High] Jurisdiction (page 8, section "(a) Generally. Upon the Termination Date:")

> Any dispute or claim relating in any way to your use of the Services, or to any products or services sold or distributed by AWS will be adjudicated in the Governing Courts, and you consent to exclusive jurisdiction and venue in the Governing Courts, subject to the additional provisions below.

**Warning:** You must travel to Amazon's designated court location, potentially far away, if you want to take legal action against them.

**What it means:** You give up your right to sue AWS in your local hometown court. Instead, you agree that only specific courts chosen by AWS have the power to hear your case.

**What you can do:** Check the location of the governing court before signing up, and consider whether traveling there for a dispute is realistic.

**Why (j.high):** Court cases must be held away from where the user lives (another city or country). By providing that disputes will be adjudicated in the Governing Courts and requiring consent to exclusive jurisdiction and venue, the clause compels users to litigate away from home.

**Compared with expert-graded clauses:**
- E525 (Tripadvisor, experts: High): "You hereby consent to the exclusive jurisdiction and venue of courts in Massachusetts, USA and stipulate to the fairness and convenience of proceedings in such courts for all disputes arising out of or relating to the us"
- E410 (Snap, experts: High): "You and Snap Group Limited consent to the exclusive jurisdiction of those courts."
- E43 (Dropbox, experts: High): "Both you and Dropbox consent to venue and personal jurisdiction in such courts."

*Evidence check: quote found word for word in the document.*

## [High] Jurisdiction (page 9, section "(a) Generally. Upon the Termination Date:")

> The Governing Courts will have exclusive jurisdiction for the sole purposes of (i) ensuring the commencement of the arbitral proceedings; and (ii) granting conservatory and interim measures prior to the constitution of the arbitral
>
> tribunal.

**Warning:** You may have to travel far away and pay high costs to take early legal action in a specific court chosen by the company.

**What it means:** If you need emergency court orders or help starting arbitration, you can only go to a specific court picked by AWS. You cannot use your local hometown court.

**What you can do:** Check which court is named in your agreement, and talk to an advisor if you expect you might ever need urgent legal orders.

**Why (j.high):** Court cases must be held away from where the user lives (another city or country). By giving the specified 'Governing Courts' exclusive jurisdiction for arbitral commencement and interim measures, the clause forces users to litigate in a specific court away from where they live.

**Compared with expert-graded clauses:**
- E410 (Snap, experts: High): "You and Snap Group Limited consent to the exclusive jurisdiction of those courts."
- E525 (Tripadvisor, experts: High): "You hereby consent to the exclusive jurisdiction and venue of courts in Massachusetts, USA and stipulate to the fairness and convenience of proceedings in such courts for all disputes arising out of or relating to the us"
- E46 (Dropbox, experts: High): "If the agreement to arbitrate is found not to apply to you or your claim, you agree to the exclusive jurisdiction of the state and federal courts in San Francisco County, California to resolve your claim."

*Evidence check: quote found word for word in the document.*

## [High] Arbitration (page 10, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by arbitration administered by the Singapore International Arbitration Centre (“SIAC”) in accordance with the then-applicable Arbitration Rules of SIAC, and judgment on the arbitral award may be entered in any court having jurisdiction.

**Warning:** You must travel to Singapore or hire help there to handle legal disagreements, which can be very expensive.

**What it means:** If you contract with AWS Malaysia, you cannot use your local courts or local arbitration. All fights must be handled through an arbitration centre located in Singapore.

**What you can do:** Check whether your business or project can afford handling a serious dispute abroad before you sign up.

**Why (a.high):** Arbitration takes place away from the user's home country or state, or the arbitrator decides by discretion rather than by law. For customers contracting with AWS Malaysia, the clause mandates arbitration administered by SIAC in Singapore, which is outside the user's home country.

**Compared with expert-graded clauses:**
- E206 (Grindr, experts: Medium): "You and We agree that the arbitrator’s award shall be final and binding, and judgment on the award rendered by the arbitrator may be entered in any court having jurisdiction thereof."
- E302 (Quora, experts: Medium): "The ADR provider and the parties must comply with the following rules: a) the arbitration shall be conducted by telephone, online and/or be solely based on written submissions, as selected by the party initiating the arb"
- E204 (Grindr, experts: Medium): "Any Covered Dispute Matter must be asserted individually in binding arbitration administered by the American Arbitration Association (“AAA”) in accordance with its Consumer Arbitration Rules (including utilizing desk, ph"

*Evidence check: quote found word for word in the document.*

## [High] Jurisdiction (page 10, section "(a) Generally. Upon the Termination Date:")

> The courts at New Delhi shall have the exclusive jurisdiction for all arbitral applications.

**Warning:** You will have to travel to New Delhi to file certain court papers, even if you live far away.

**What it means:** If you need court help related to your arbitration, you are only allowed to go to courts located in New Delhi. You cannot use your local court.

**What you can do:** Keep in mind that taking legal steps will require working with courts in New Delhi, and factor that travel or legal cost into your plans.

**Why (j.high):** Court cases must be held away from where the user lives (another city or country). The clause grants 'exclusive jurisdiction' to courts in New Delhi for all arbitral applications, requiring users outside New Delhi to travel to another city.

**Compared with expert-graded clauses:**
- E410 (Snap, experts: High): "You and Snap Group Limited consent to the exclusive jurisdiction of those courts."
- E525 (Tripadvisor, experts: High): "You hereby consent to the exclusive jurisdiction and venue of courts in Massachusetts, USA and stipulate to the fairness and convenience of proceedings in such courts for all disputes arising out of or relating to the us"
- E435 (Spotify, experts: High): "In some cases, that jurisdiction will be “exclusive”, meaning that no other countries’ courts can preside over the matter; have jurisdiction; in other cases, the jurisdiction is “non-exclusive”, meaning that other countr"

*Evidence check: quote found word for word in the document.*

## [High] Arbitration (page 11, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by arbitration administered by the International Chamber of Commerce International Court of Arbitration (the “ICC Court”) in accordance with the then-applicable arbitration rules (the “ICC Rules”).The arbitration proceedings will be conducted in English, and the seat of arbitration will be Zurich.

**Warning:** You cannot resolve disputes in Turkey and must pay to handle them in Switzerland in English.

**What it means:** If you use AWS Turkey, all disputes must go to arbitration in Zurich, Switzerland. The proceedings will be run by an international group entirely in English.

**What you can do:** Make sure you have resources or support in place to handle international proceedings before signing this agreement.

**Why (a.high):** Arbitration takes place away from the user's home country or state, or the arbitrator decides by discretion rather than by law. For contracts with AWS Turkey, disputes are sent to arbitration seated in Zurich, Switzerland, compelling Turkish users to arbitrate outside their home country.

**Compared with expert-graded clauses:**
- E408 (Snap, experts: High): "There will be one arbitrator (to be appointed by the LCIA), the arbitration will take place in London, and the arbitration will be conducted in English."
- E203 (Grindr, experts: High): "You and We agree that this Agreement and each of its parts evidence a transaction involving interstate commerce, and the Federal Arbitration Act applies in all cases and governs the interpretation and enforcement of the "

*Evidence check: quote found word for word in the document.*

## [High] Jurisdiction (page 11, section "(a) Generally. Upon the Termination Date:")

> The Governing Courts will have exclusive jurisdiction for the sole purposes of (i) ensuring the commencement of the arbitral proceedings; and (ii) granting conservatory and interim measures prior to the constitution of the arbitral tribunal.

**Warning:** You are forced to go to an out-of-town court if you need immediate emergency legal orders.

**What it means:** If you need emergency court protections or help starting arbitration, only specific courts chosen by AWS can hear your case, not your local community court.

**What you can do:** Locate which court applies to your region under the contract terms and keep this information saved.

**Why (j.high):** Court cases must be held away from where the user lives (another city or country). The clause gives exclusive jurisdiction to designated Governing Courts for arbitral commencement and interim relief, requiring court proceedings away from the user's home jurisdiction.

**Compared with expert-graded clauses:**
- E410 (Snap, experts: High): "You and Snap Group Limited consent to the exclusive jurisdiction of those courts."
- E525 (Tripadvisor, experts: High): "You hereby consent to the exclusive jurisdiction and venue of courts in Massachusetts, USA and stipulate to the fairness and convenience of proceedings in such courts for all disputes arising out of or relating to the us"
- E46 (Dropbox, experts: High): "If the agreement to arbitrate is found not to apply to you or your claim, you agree to the exclusive jurisdiction of the state and federal courts in San Francisco County, California to resolve your claim."

*Evidence check: quote found word for word in the document.*

## [Medium] Contract by using (page 1, section "See What's Changed")

> This Agreement takes effect when you click an “I Accept” button or check box presented with these terms or, if earlier, when you use any of the Services (the “Effective Date”).

**Warning:** Just trying out the service binds you to these rules, even if you never clicked agree.

**What it means:** You accept this contract the moment you click agree or as soon as you start using the service, whichever happens first.

**What you can do:** Read the main terms before using the service so you are not surprised by rules you never saw.

**Why (use.medium):** Using or accessing the service counts as accepting the terms. The clause provides that the agreement takes effect if earlier 'when you use any of the Services', making use alone an acceptance of the terms.

**Compared with expert-graded clauses:**
- E226 (Linkedin, experts: Medium): "When you use our Services you agree to all of these terms."
- E413 (Snap, experts: Medium): "Those additional terms and conditions, which will be available with the relevant Services, then become part of your agreement with us if you use those Services."

*Evidence check: quote found word for word in the document.*

## [Medium] Privacy included (page 2, section "See What's Changed > 1. AWS Responsibilities")

> We will only use your Account Information in accordance with the Privacy Notice, and you consent to such usage.

**Warning:** Agreeing to this contract also means automatically agreeing to how they collect and handle your personal data.

**What it means:** The company links its privacy notice directly to these terms. By signing up, you give them permission to use your account details.

**What you can do:** Read their Privacy Notice separately to see how your personal info will be used.

**Why (pinc.medium):** Accepting the terms also counts as accepting the privacy policy. The clause states that the provider will use account information according to the Privacy Notice and that 'you consent to such usage', bundling privacy acceptance into the terms.

**Compared with expert-graded clauses:**
- E152 (Google, experts: Medium): "By using our Services, you agree that Google can use such data in accordance with our Privacy Policies."
- E170 (Grindr, experts: Medium): "You consent to the collection, retention, use, and sharing of this information as set forth in Our Privacy Policy."
- E88 (Evernote, experts: Medium): "By using the Service, you acknowledge, accept and agree with all provisions of the Privacy Policy, including, without limitation, the use and treatment of the text, images, and other data you choose to input, upload, or "

*Evidence check: quote found word for word in the document.*

## [Medium] Unilateral change (page 2, section "See What's Changed > 1. AWS Responsibilities")

> We may change or discontinue any of the Services from time to time.

**Warning:** A feature or tool you rely on could change or disappear without warning.

**What it means:** The company can modify or shut down any part of its services at any time.

**What you can do:** Keep regular backups of your work outside this platform so you do not lose critical projects.

**Why (ch.medium):** The provider can change the terms or the service on its own, with or without notice. The provider reserves the right to 'change or discontinue any of the Services from time to time' on its own initiative.

**Compared with expert-graded clauses:**
- E233 (Linkedin, experts: High): "We may change, suspend or discontinue any of our Services."
- E313 (Skype, experts: Medium): "Skype may need to change or withdraw the number allocated to you from time to time."
- E316 (Skype, experts: Medium): "3.1 Skype may make changes to these Terms from time to time."

*Evidence check: quote found word for word in the document.*

## [Medium] Unilateral change (page 2, section "See What's Changed > 1. AWS Responsibilities")

> We may change, discontinue or add Service Level Agreements, provided, however, that we will provide at least 90 days’ advance notice for adverse changes to any Service Level Agreement.

**Warning:** The quality or uptime promises you rely on can be lowered after a three-month notice.

**What it means:** The company can change or drop its service promises, but they must give you at least 90 days of notice for harmful changes.

**What you can do:** Watch for email updates about service level changes so you can switch plans if needed.

**Why (ch.medium):** The provider can change the terms or the service on its own, with or without notice. AWS reserves the right to unilaterally 'change, discontinue or add Service Level Agreements', subject to 90 days' advance notice for adverse changes.

**Compared with expert-graded clauses:**
- E28 (Dropbox, experts: Medium): "We may change the fees in effect but will give you advance notice of these changes via a message to the email address associated with your account."
- E473 (Tinder, experts: Medium): "We may make changes to this Agreement and to the Service from time to time."

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 2, section "See What's Changed > 1. AWS Responsibilities")

> Except to the extent caused by our breach of this Agreement, (a) you are responsible for all activities that occur under your account, regardless of whether the activities are authorized by you or undertaken by you, your employees or a third party (including your contractors, agents or End Users), and (b) we and our affiliates are not responsible for unauthorized access to your account.

**Warning:** If a hacker gets into your account, you pay for their activity, not the company.

**What it means:** You must take full blame and cover costs for anything done through your account, even if someone breaks in without your permission.

**What you can do:** Turn on two-factor authentication and use a strong, unique password to stop hackers.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause broadly disclaims responsibility by stating 'we and our affiliates are not responsible for unauthorized access to your account'.

**Compared with expert-graded clauses:**
- E510 (Tripadvisor, experts: Medium): "AS A USER OF THIS WEBSITE, INCLUDING INSTANT BOOKING, YOU UNDERSTAND AND AGREE THAT: (1) NEITHER TRIPADVISOR NOR ITS AFFILIATES WILL HAVE ANY LIABILITY TO YOU OR OTHERS FOR ANY UNAUTHORIZED TRANSACTIONS MADE USING YOUR P"

*Evidence check: quote found word for word in the document.*

## [Medium] Unilateral change (page 3, section "See What's Changed > 1. AWS Responsibilities")

> We may increase or add new fees and charges for any existing Services you are using by giving you at least 30 days’ prior notice.

**Warning:** Your bill could go up or new fees could appear after a 30-day notice.

**What it means:** The company can increase prices or add extra charges for services you already use by giving you 30 days of notice.

**What you can do:** Keep an eye on billing emails so you can cancel before higher prices kick in.

**Why (ch.medium):** The provider can change the terms or the service on its own, with or without notice. The clause permits the provider to unilaterally 'increase or add new fees and charges for any existing Services' upon 30 days' prior notice.

**Compared with expert-graded clauses:**
- E173 (Grindr, experts: Medium): "We reserve the right at any time to charge fees for access to all or portions of the Grindr Services and change any such pricing at any time provided that any changes will not affect the fees for any Premium Services tha"

*Evidence check: quote found word for word in the document.*

## [Medium] Unilateral termination (page 4, section "See What's Changed > 1. AWS Responsibilities")

> Either party may terminate this Agreement for cause if the other party is in material breach of this Agreement and the material breach remains uncured for a period of 30 days from receipt of notice by the other party.

**Warning:** If you break a major rule, you only get 30 days to fix it before your account ends.

**What it means:** Either you or the company can end the contract if the other breaks a serious rule and fails to fix it within 30 days.

**What you can do:** Respond immediately to any warning emails to fix issues before the 30-day timer runs out.

**Why (ter.medium):** The clause states specific reasons for ending the account (for example breaking the terms), with notice. Termination requires cause ('material breach') and provides a specific cure period of '30 days from receipt of notice', but does not mention data export.

**Compared with expert-graded clauses:**
- E223 (Grindr, experts: Medium): "Grindr may only terminate Your account if You breach this Agreement or violate the law."
- E31 (Dropbox, experts: Medium): "We won’t provide notice before termination where: (a) you’re in material breach of these Terms, (b) doing so would cause us legal liability or compromise our ability to provide the Services to our other users, or (c) we'"
- E62 (Electronic_Arts, experts: Medium): "If you attempt to circumvent, disable or tamper with these technical protection measures, the EA PC Product may not function properly and this License shall terminate for your material breach."

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 6, section "(a) Generally. Upon the Termination Date:")

> In addition, AWS will have no obligations or liability arising from your or any End User’s use of the Services after AWS has notified you to discontinue such use.

**Warning:** If they tell you to stop using a tool and you keep going, you cannot hold them responsible for any problems.

**What it means:** Once the company warns you to discontinue using a service, they take no responsibility for anything that goes wrong if you keep using it.

**What you can do:** Stop using any tool immediately if you receive a formal notice from the company.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause completely excludes obligations and liability arising from continued use of the services after AWS gives notice to discontinue.

**Compared with expert-graded clauses:**
- E386 (Skyscanner, experts: Medium): "Subject to these Terms and to the extent permitted by law, our maximum aggregate liability to you arising out of or in connection with these Terms or your access to, use of, or inability to access or use, our Services or"
- E157 (Google, experts: Medium): "To the extent permitted by law, the total liability of Google and its suppliers and distributors for any claims under these terms, including for any implied warranties, is limited to the amount that you paid us to use th"

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 6, section "(a) Generally. Upon the Termination Date:")

> The remedies provided in this Section 7.2 are the sole and exclusive remedies for any third-party claims of infringement or misappropriation of intellectual property rights by the Services or by Your Content.

**Warning:** You cannot seek extra damages outside this agreement if someone claims your content violates copyright laws.

**What it means:** If someone accuses you of copying work or stealing ideas, the remedies listed in this section are the only ones you can use.

**What you can do:** Only upload content you created or have full rights to use.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause restricts available relief by establishing that the stated provisions are the 'sole and exclusive remedies' for third-party intellectual property claims.

**Compared with expert-graded clauses:**
- E189 (Grindr, experts: Medium): "You understand that when using the Grindr Services, You will be exposed to User Content from a variety of sources, and that Grindr is not responsible for the accuracy, usefulness, safety, or intellectual property rights "
- E393 (Snap, experts: Medium): "So we cannot—and do not—take responsibility for any content that others provide through the Services."

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 7, section "(a) Generally. Upon the Termination Date:")

> EXCEPT FOR PAYMENT OBLIGATIONS UNDER SECTION 7, NEITHER AWS NOR YOU, NOR ANY OF THEIR AFFILIATES OR LICENSORS, WILL HAVE LIABILITY TO THE OTHER UNDER ANY CAUSE OF ACTION OR THEORY OF LIABILITY, EVEN IF A PARTY HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH LIABILITY, FOR (A) INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL OR EXEMPLARY DAMAGES, (B) THE VALUE OF YOUR CONTENT, (C) LOSS OF PROFITS, REVENUES, CUSTOMERS, OPPORTUNITIES, OR GOODWILL, OR (D) UNAVAILABILITY OF THE SERVICES OR AWS CONTENT (THIS DOES NOT LIMIT ANY SERVICE CREDITS UNDER SERVICE LEVEL AGREEMENTS).

**Warning:** If the service crashes or loses your work, Amazon will not pay you for your lost data, profits, or missed opportunities.

**What it means:** Neither you nor AWS is responsible for indirect losses or lost income caused by outages. Even if you lose valuable files or business deals, AWS will not cover that cost.

**What you can do:** Back up all your important data in another place so you do not rely only on AWS.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause excludes liability for broad categories of damages, including indirect, consequential, and exemplary damages, loss of profits, and service unavailability.

**Compared with expert-graded clauses:**
- E404 (Snap, experts: Medium): "When permitted by law, Snap Group Limited, Snap Inc., and our affiliates, directors, officers, stockholders, employees, licensors, and agents, will not be liable for any indirect, incidental, special, consequential, puni"
- E493 (Tinder, experts: Medium): "TO THE FULLEST EXTENT PERMITTED BY APPLICABLE LAW, IN NO EVENT WILL TINDER, ITS AFFILIATES, EMPLOYEES, LICENSORS OR SERVICE PROVIDERS BE LIABLE FOR ANY INDIRECT, CONSEQUENTIAL, EXEMPLARY, INCIDENTAL, SPECIAL OR PUNITIVE "
- E268 (Pinterest, experts: Medium): "TO THE MAXIMUM EXTENT PERMITTED BY LAW, PINTEREST SHALL NOT BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL OR PUNITIVE DAMAGES, OR ANY LOSS OF PROFITS OR REVENUES, WHETHER INCURRED DIRECTLY OR INDIRECTLY,"

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 7, section "(a) Generally. Upon the Termination Date:")

> EXCEPT FOR PAYMENT OBLIGATIONS UNDER SECTION 7, THE AGGREGATE LIABILITY UNDER THIS AGREEMENT OF EITHER AWS OR YOU, AND ANY OF OUR RESPECTIVE AFFILIATES OR LICENSORS, WILL NOT EXCEED THE AMOUNTS PAID BY YOU TO AWS UNDER THIS AGREEMENT FOR THE SERVICES THAT GAVE RISE TO THE LIABILITY DURING THE 12 MONTHS BEFORE THE LIABILITY AROSE; EXCEPT THAT NOTHING IN THIS SECTION 9 WILL LIMIT (A) YOUR OBLIGATION TO PAY AWS FOR YOUR USE OF THE SERVICES PURSUANT TO SECTION 3, OR ANY OTHER PAYMENT OBLIGATIONS UNDER THIS AGREEMENT, OR (B) ANY PARTY'S LIABILITY TO THE EXTENT SUCH LIABILITY CANNOT BE LIMITED UNDER APPLICABLE LAW.

**Warning:** If Amazon causes you serious financial damage, the most money you can get back is what you paid them over the last year.

**What it means:** The total amount of money AWS might owe you for any mistakes is capped. It cannot exceed what you paid them for that specific service over the past twelve months.

**What you can do:** Keep track of your monthly bills and receipts so you know the maximum amount you could ever claim.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause caps total liability to the amount paid during the preceding 12 months, preserving liability only to the extent it cannot be limited under applicable law.

**Compared with expert-graded clauses:**
- E200 (Grindr, experts: Medium): "IN NO EVENT SHALL GRINDR’S (OR ITS AFFILIATES’, CONTRACTORS’, EMPLOYEES’, AGENTS’, SUPPLIERS’, OR THIRD-PARTY LICENSORS’ OR SUPPLIERS’) TOTAL LIABILITY TO YOU FOR ALL DAMAGES, LOSSES, AND CAUSES OF ACTION ARISING OUT OF "
- E405 (Snap, experts: Medium): "In no event will Snap Group Limited, Snap Inc., or their affiliates’ aggregate liability for all claims relating to the Services exceed the greater of £100 GBP or the amount you paid Snap Group Limited, if any, in the la"
- E218 (Grindr, experts: Medium): "Nothing in this Agreement excludes or limits Grindr’s (or its affiliated companies’, contractors’, subcontractors’, directors’, officers’, employees’, agents’, third party suppliers’ or licensors’) liability to the exten"

*Evidence check: quote found word for word in the document.*

## [Medium] Unilateral change (page 7, section "(a) Generally. Upon the Termination Date:")

> We may modify this Agreement (including any Policies) at any time by posting a revised version on the AWS Site or by otherwise notifying you in accordance with Section 11.10.

**Warning:** Amazon can change these terms at any time just by posting an update online or emailing you.

**What it means:** The company does not need your permission to update the rules. They can make changes whenever they want by publishing new terms on their website or sending you a notice.

**What you can do:** Check the AWS website regularly and read any policy update emails they send you.

**Why (ch.medium):** The provider can change the terms or the service on its own, with or without notice. 'We may modify this Agreement... at any time' allows the provider to unilaterally change the terms simply by posting a revised version or providing notice.

**Compared with expert-graded clauses:**
- E80 (Electronic_Arts, experts: Medium): "EA may modify this Agreement from time to time, so please review it frequently."
- E303 (Quora, experts: Medium): "We may amend this Agreement (including any policies, such as the Privacy Policy , Acceptable Use Policy, Copyright Policy, and Trademark Policy that are incorporated into this Agreement) at any time, in our sole discreti"
- E133 (Garmin, experts: Medium): "Garmin may modify these Terms of Use at any time by updating this posting."

*Evidence check: quote found word for word in the document.*

## [Medium] Contract by using (page 7, section "(a) Generally. Upon the Termination Date:")

> By continuing to use the Services or AWS Content after the effective date of any modifications to this
>
> Agreement, you agree to be bound by the modified terms.

**Warning:** If you keep using the service after the rules change, you automatically accept the new rules.

**What it means:** You do not have to click agree for new terms to take effect. Simply logging in or keeping your servers running counts as agreeing to whatever new rules Amazon posted.

**What you can do:** If you do not like a new rule, close your account and stop using the service immediately.

**Why (use.medium):** Using or accessing the service counts as accepting the terms. 'By continuing to use the Services... you agree to be bound by the modified terms' makes continued use of the service count as acceptance of changed terms.

**Compared with expert-graded clauses:**
- E50 (Dropbox, experts: Medium): "By continuing to use or access the Services after the updates come into effect, you agree to be bound by the revised Terms."
- E283 (Pinterest, experts: Medium): "By continuing to access or use Pinterest after revisions become effective, you agree to be bound by the new Terms."

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 8, section "(a) Generally. Upon the Termination Date:")

> Except for payment obligations, neither party nor any of their affiliates will be liable for any delay or failure to perform any obligation under this Agreement where the delay or failure results from any cause beyond its reasonable control, including acts of God, labor disputes or other industrial disturbances, electrical or power outages, utilities or other telecommunications failures, earthquake, storms or other elements of nature, blockages, embargoes, riots, acts or orders of government, acts of terrorism, or war.

**Warning:** Amazon will not compensate you if their servers go down due to power cuts, weather events, or internet outages.

**What it means:** If AWS stops working because of events outside their direct control, such as major storms, blackouts, or telecom failures, they are not legally responsible for the disruption.

**What you can do:** Set up duplicate systems across different regions or providers so unexpected blackouts do not shut down your projects.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause excludes liability for failures or delays arising from broad causes beyond reasonable control, including power outages and telecommunications failures.

**Compared with expert-graded clauses:**
- E447 (Terravision, experts: Medium): "Terravision is not liable for circumstances beyond their reasonable control."
- E69 (Electronic_Arts, experts: Medium): "IF YOU LIVE IN THE EEA OR SWITZERLAND, EA AND ITS EMPLOYEES, LICENSORS AND BUSINESS PARTNERS WILL NOT BE LIABLE TO YOU FOR ANY LOSSES OR DAMAGES ARISING FROM YOUR ACTIONS OR BREACH OF THIS AGREEMENT, OR WHICH ARISE AS A "
- E440 (Terravision, experts: Medium): "Terravision is not liable for circumstances beyond its reasonable control such as heavy traffic or traffic accidents."

*Evidence check: quote found word for word in the document.*

## [Medium] Choice of law (page 8, section "(a) Generally. Upon the Termination Date:")

> The Governing Laws, without reference to conflict of law rules, govern this Agreement and any dispute of any sort that might arise between you and us.

**Warning:** If you have a dispute with Amazon, the legal rules of their chosen region apply instead of your local laws.

**What it means:** Any disagreement will be judged according to the specific laws Amazon picked in the contract, even if your local consumer protection laws would normally protect you differently.

**What you can do:** Review the specific regional terms linked to your account to see which government's laws govern your agreement.

**Why (law.medium):** Any law other than the user's own country's law applies (the usual case). The clause designates specified Governing Laws to govern the agreement and any disputes, applying a law other than the law of the user's home country.

**Compared with expert-graded clauses:**
- E498 (Tinder, experts: Medium): "For members residing in the EU or European Economic Area or elsewhere where our arbitration agreement is prohibited by law, the laws of Texas, U.S.A., excluding Texas’s conflict of laws rules, will apply to any disputes "
- E259 (Mozilla, experts: Medium): "The Communications and these Terms are governed by the laws of the state of California, U.S.A., excluding its conflict of law provisions."
- E247 (Linkedin, experts: Medium): "If you live in the Designated Countries: You and LinkedIn Ireland agree that the laws of Ireland, excluding conflict of laws rules, shall exclusively govern any dispute relating to this Contract and/or the Services."

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 9, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by binding arbitration, rather than in court, except that either party may elect to proceed in small claims court if your claims qualify.

**Warning:** You give up the right to take most claims to an ordinary court and judge, using private arbitration instead.

**What it means:** Unless your issue qualifies for small claims court, any legal fight will be decided by a private arbitrator rather than a public judge in a standard courtroom.

**What you can do:** For smaller monetary losses, check if your local small claims court is an option before filing for arbitration.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). 'Disputes will be resolved by binding arbitration, rather than in court' requires disputes to go to binding arbitration, eliminating standard access to court.

**Compared with expert-graded clauses:**
- E117 (Evernote, experts: Medium): "If you reside in the United States or are otherwise subject to the US Federal Arbitration Act, you and Evernote agree that any and all disputes or claims that have arisen or may arise between us - except any dispute rela"
- E373 (Skype, experts: Medium): "If you and a Disputed Party do not resolve any dispute by informal negotiation or in small claims court, any other effort to resolve the dispute will be conducted exclusively by binding arbitration governed by the United"
- E275 (Pinterest, experts: Medium): "If Pinterest hasn’t been able to resolve the dispute with you informally, we each agree to resolve any claim, dispute, or controversy (excluding claims for injunctive or other equitable relief) arising out of or in conne"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 9, section "(a) Generally. Upon the Termination Date:")

> We and you agree that any dispute resolution proceedings will be conducted only on an individual basis and not in a class, consolidated or representative action.

**Warning:** You cannot join together with other affected users in a group lawsuit if Amazon harms many people at once.

**What it means:** You can only bring a dispute on your own. You cannot join a class action lawsuit or share legal costs with other customers who suffered the same problem.

**What you can do:** Keep detailed personal records and logs of your service problems so you can represent yourself if an issue arises.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). The clause waives the right to participate in class, consolidated, or representative actions, requiring dispute resolution solely on an individual basis.

**Compared with expert-graded clauses:**
- E52 (Electronic_Arts, experts: Medium): "FOR RESIDENTS OF CERTAIN COUNTRIES, YOU AGREE TO THE ARBITRATION AGREEMENT AND CLASS ACTION WAIVER DESCRIBED IN SECTION 15 TO RESOLVE ANY DISPUTES WITH EA."
- E437 (Spotify, experts: Medium): "You and Spotify agree that any dispute, claim, or controversy between you and Spotify arising in connection with or relating in any way to these Agreements or to your relationship with Spotify as a user of the Service (w"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 9, section "(a) Generally. Upon the Termination Date:")

> If for any reason a claim proceeds in court rather than in arbitration we and you waive any right to a jury trial.

**Warning:** If your case ever goes to court, you give up the right to have a jury of ordinary people decide it.

**What it means:** Even if a lawsuit ends up in an ordinary courtroom, a judge will make the final decision all by themselves, without any input from a public jury.

**What you can do:** Keep this in mind when considering legal steps, and seek student legal advice on campus if a serious dispute happens.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). The clause explicitly states that parties 'waive any right to a jury trial' if a dispute proceeds in court.

**Compared with expert-graded clauses:**
- E276 (Pinterest, experts: Medium): "You agree that, by agreeing to these Terms of Service, the U.S. Federal Arbitration Act governs the interpretation and enforcement of this provision, and that you and Pinterest are each waiving the right to a trial by ju"
- E205 (Grindr, experts: Medium): "You and We agree that the arbitrator, and not any federal, international, state, or local court or agency, shall have exclusive authority to resolve any dispute relating to the interpretation, applicability, enforceabili"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 9, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by arbitration in accordance with the then-applicable rules of the Arbitration Foundation of Southern Africa, and judgment on the arbitral award must be entered in the Governing Court.

**Warning:** Any formal legal dispute must follow the private rules of an arbitration organization based in Southern Africa.

**What it means:** Instead of going to standard court, you must follow the arbitration rules set by the Arbitration Foundation of Southern Africa, and their decision is final.

**What you can do:** Look up the basic rules of this arbitration group online so you understand their procedures and costs in advance.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). The clause mandates that disputes be resolved by arbitration under the rules of the Arbitration Foundation of Southern Africa.

**Compared with expert-graded clauses:**
- E302 (Quora, experts: Medium): "The ADR provider and the parties must comply with the following rules: a) the arbitration shall be conducted by telephone, online and/or be solely based on written submissions, as selected by the party initiating the arb"
- E209 (Grindr, experts: Medium): "YOU MAY OPT-OUT OF ARBITRATION."

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 9, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by binding arbitration, rather than in court, in accordance with the then-applicable Rules of Arbitration of the International Chamber of Commerce, and judgment on the arbitral award may be entered in any court having jurisdiction.

**Warning:** You must resolve disputes through international private arbitration rather than a regular court in your home country.

**What it means:** Disagreements are decided by a private panel under the rules of the International Chamber of Commerce. You cannot bring a standard lawsuit in your local public court.

**What you can do:** Check the International Chamber of Commerce dispute fees online to see if pursuing a claim would be worth the cost.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). The clause mandates binding arbitration under the International Chamber of Commerce rules rather than court proceedings.

**Compared with expert-graded clauses:**
- E206 (Grindr, experts: Medium): "You and We agree that the arbitrator’s award shall be final and binding, and judgment on the award rendered by the arbitrator may be entered in any court having jurisdiction thereof."
- E302 (Quora, experts: Medium): "The ADR provider and the parties must comply with the following rules: a) the arbitration shall be conducted by telephone, online and/or be solely based on written submissions, as selected by the party initiating the arb"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 10, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by arbitration administered by the New Zealand Dispute Resolution Centre (“NZDRC”) in accordance with the then-applicable Arbitration Rules of NZDRC, and judgment on the arbitral award may be entered in any court having jurisdiction.

**Warning:** You give up your right to sue in court and must use an official New Zealand arbitration group instead.

**What it means:** Any disagreement with AWS New Zealand must go through a private decision maker at the New Zealand Dispute Resolution Centre, following their set rules, instead of a judge in court.

**What you can do:** Keep copies of all your account records and communications so you have evidence ready if a disagreement ever happens.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). The clause requires disputes with AWS New Zealand to be resolved through binding arbitration administered by NZDRC in New Zealand in accordance with established procedural rules.

**Compared with expert-graded clauses:**
- E206 (Grindr, experts: Medium): "You and We agree that the arbitrator’s award shall be final and binding, and judgment on the award rendered by the arbitrator may be entered in any court having jurisdiction thereof."
- E204 (Grindr, experts: Medium): "Any Covered Dispute Matter must be asserted individually in binding arbitration administered by the American Arbitration Association (“AAA”) in accordance with its Consumer Arbitration Rules (including utilizing desk, ph"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 10, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by binding arbitration, rather than in court.

**Warning:** You cannot take the company to a regular court or have a jury hear your case.

**What it means:** You must solve any fight with AWS through private arbitration with an independent panel. Their decision is final and binding, and you cannot have a regular trial.

**What you can do:** Save your contracts, billing invoices, and support chats in a safe folder in case you ever need to present your case.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). The clause provides that disputes will be resolved by binding arbitration rather than in court, conducted by a panel of three arbitrators.

**Compared with expert-graded clauses:**
- E83 (Electronic_Arts, experts: Medium): "If you and EA cannot resolve a Dispute informally, you or EA may elect to have the Dispute finally and exclusively resolved by binding arbitration."
- E117 (Evernote, experts: Medium): "If you reside in the United States or are otherwise subject to the US Federal Arbitration Act, you and Evernote agree that any and all disputes or claims that have arisen or may arise between us - except any dispute rela"
- E82 (Electronic_Arts, experts: Medium): "All disputes, claims or controversies arising out of or relating to this Agreement, any EA Service and its marketing, or the relationship between you and EA ("Disputes") shall be determined exclusively by binding arbitra"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 11, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by arbitration administered by the Chinese Arbitration Association, Taipei (“CAA”) in accordance with the then-applicable Arbitration Rules of CAA, and judgment on the arbitral award may be entered in any court having jurisdiction.

**Warning:** You cannot go to a normal court and must solve any dispute through an arbitration group in Taiwan.

**What it means:** For AWS Taiwan accounts, all disagreements must be settled through private arbitration run by the Chinese Arbitration Association, Taipei, rather than in a regular courtroom.

**What you can do:** Review the group's basic process online and save all your receipts and account notices.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). For contracts with AWS Taiwan, disputes must be resolved through binding arbitration administered by the CAA in Taiwan under applicable arbitration rules.

**Compared with expert-graded clauses:**
- E206 (Grindr, experts: Medium): "You and We agree that the arbitrator’s award shall be final and binding, and judgment on the award rendered by the arbitrator may be entered in any court having jurisdiction thereof."
- E204 (Grindr, experts: Medium): "Any Covered Dispute Matter must be asserted individually in binding arbitration administered by the American Arbitration Association (“AAA”) in accordance with its Consumer Arbitration Rules (including utilizing desk, ph"

*Evidence check: quote found word for word in the document.*

## [Medium] Arbitration (page 11, section "(a) Generally. Upon the Termination Date:")

> Disputes will be resolved by binding arbitration, rather than in court, in accordance with the then-applicable Rules of Arbitration of the International Chamber of Commerce, and judgment on the arbitral award may be entered in any court having jurisdiction.

**Warning:** You give up the right to a public trial and must use private arbitration rules instead.

**What it means:** If you contract with AWS Mexico, you cannot sue in regular court. You must resolve arguments through private arbitration following rules set by the International Chamber of Commerce.

**What you can do:** Keep clean records of your service usage and payments in case you ever need to file a formal claim.

**Why (a.medium):** Disputes go to arbitration, held where the user lives and decided by law (for example binding arbitration with a class-action waiver). For contracts with AWS Mexico, disputes must be resolved through binding arbitration rather than in court in accordance with ICC arbitration rules in Mexico City.

**Compared with expert-graded clauses:**
- E206 (Grindr, experts: Medium): "You and We agree that the arbitrator’s award shall be final and binding, and judgment on the award rendered by the arbitrator may be entered in any court having jurisdiction thereof."
- E302 (Quora, experts: Medium): "The ADR provider and the parties must comply with the following rules: a) the arbitration shall be conducted by telephone, online and/or be solely based on written submissions, as selected by the party initiating the arb"

*Evidence check: quote found word for word in the document.*

## [Medium] Limitation of liability (page 14, section "Section 9.1 (Liability Disclaimers) is deleted and replaced with the following:")

> EXCEPT FOR PAYMENT OBLIGATIONS UNDER SECTION 7, NEITHER AWS NOR YOU, NOR ANY OF THEIR AFFILIATES OR LICENSORS, WILL HAVE LIABILITY TO THE OTHER UNDER ANY CAUSE OF ACTION OR THEORY OF LIABILITY, EVEN IF A PARTY HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH LIABILITY, FOR (A) INDIRECT,
>
> INCIDENTAL, CONSEQUENTIAL OR EXEMPLARY DAMAGES, (B) THE VALUE OF YOUR CONTENT,
>
> (C) LOSS OF PROFITS, REVENUES, CUSTOMERS, OPPORTUNITIES, OR GOODWILL, OR (D) UNAVAILABILITY OF THE SERVICES OR AWS CONTENT (THIS DOES NOT LIMIT ANY SERVICE CREDITS UNDER SERVICE LEVEL AGREEMENTS).”

**Warning:** The company will not pay you for lost profits, lost data, or business downtime if things break.

**What it means:** If AWS crashes or loses your files, they will not pay for the value of your content, lost sales, or extra harm to your business. They only cover standard service credits.

**What you can do:** Always make your own independent backups of all important files and data on another service or drive.

**Why (ltd.medium):** Liability is excluded or limited for broad kinds of losses or causes (data loss, service interruptions, indirect damages, third parties), often 'to the fullest extent permitted by law'. The clause excludes liability for broad categories of damages, including indirect, consequential, and exemplary damages, loss of profits, value of content, and service unavailability.

**Compared with expert-graded clauses:**
- E493 (Tinder, experts: Medium): "TO THE FULLEST EXTENT PERMITTED BY APPLICABLE LAW, IN NO EVENT WILL TINDER, ITS AFFILIATES, EMPLOYEES, LICENSORS OR SERVICE PROVIDERS BE LIABLE FOR ANY INDIRECT, CONSEQUENTIAL, EXEMPLARY, INCIDENTAL, SPECIAL OR PUNITIVE "
- E404 (Snap, experts: Medium): "When permitted by law, Snap Group Limited, Snap Inc., and our affiliates, directors, officers, stockholders, employees, licensors, and agents, will not be liable for any indirect, incidental, special, consequential, puni"
- E104 (Evernote, experts: Medium): "YOU EXPRESSLY UNDERSTAND AND AGREE THAT EVERNOTE, ITS SUBSIDIARIES, AFFILIATES, SERVICE PROVIDERS, AND LICENSORS, AND OUR AND THEIR RESPECTIVE OFFICERS, EMPLOYEES, AGENTS AND SUCCESSORS SHALL NOT BE LIABLE TO YOU FOR ANY"

*Evidence check: quote found word for word in the document.*

## [Low] Broad licence to your content (page 5, section "(a) Generally. Upon the Termination Date:")

> You consent to our use of Your Content to provide the Services to you and any End Users.

**Warning:** The company can access your files only to make the service work for you.

**What it means:** You give them permission to use your content, but only as needed to run the service for you and your users.

**What you can do:** No action is needed, but check their privacy settings to control who sees your work.

**Why (content_license.low):** A licence limited to running the service. The license to user content is strictly limited to what is needed 'to provide the Services to you and any End Users'.

*Evidence check: quote found word for word in the document.*

## [Low] Limitation of liability (page 14, section "(a) Generally. Upon the Termination Date:")

> a. Section 7.1 will not apply to the extent the applicable Losses or damages are caused by AWS’s gross negligence or criminal misconduct.

**Warning:** You can still hold the company responsible if they commit serious crimes or extreme negligence.

**What it means:** This clause is in your favor. It ensures that AWS cannot hide behind liability limits if they cause harm through extreme carelessness or criminal acts.

**What you can do:** You do not need to change anything; just keep records of any major service issues or losses.

**Why (ltd.low):** The clause explicitly keeps the liabilities the law does not allow to be excluded. The clause explicitly preserves liability by stating that indemnification limits will not apply where losses are caused by AWS's gross negligence or criminal misconduct.

**Compared with expert-graded clauses:**
- E267 (Pinterest, experts: Low): "If you're a consumer in the EEA, we don’t exclude or limit any liability for gross negligence, intent, or death or personal injury caused by our negligence or willful misconduct."
- E432 (Spotify, experts: Low): "Nothing in the Agreements removes or limits Spotify’s liability for fraud, fraudulent misrepresentation, death or personal injury caused by its negligence, and, if required by applicable law, gross negligence."

*Evidence check: quote found word for word in the document.*

---

*This report is generated by AI to help you read the terms. It is not legal advice and may miss or misjudge clauses. Every quote is checked against the document; read the original before deciding.*
