"""
Evidence rules shared by the checks pillar and the AI pillar.

Big picture: some plain, pure rules are needed by both checks/ (to judge a site) and ai/ (to
decide what to send to the AI): which form fields are personal data, which links lead to the
privacy notice, where the notice text is, and what counts as a privacy contact. They live
here so the two pillars never import each other (ARCHITECTURE §3). No database, network or
AI calls here, ever (ADR-0011).
"""
