"""
The AI pillar: optional Claude calls that sharpen interpretive checks (ADR-0005).

Big picture: stage 2 of a scan, "enrich" (ADR-0011). Everything here is optional: with no API
key, no budget left, or any failure, it returns nothing and the checks use their keyword
rules exactly as in M3. Only the privacy-notice text and form-field labels are ever sent
(ARCHITECTURE §11), and every answer is cached so an unchanged site costs nothing twice.
"""
