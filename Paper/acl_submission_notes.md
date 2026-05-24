# ACL submission notes for ProfileFoundry

These are drafting notes, not part of the paper.

## Sources consulted

- ACLPUB formatting guidelines: https://acl-org.github.io/ACLPUB/formatting.html
- ARR common submission problems: https://aclrollingreview.org/authorchecklist
- Official ACL style files: https://github.com/acl-org/acl-style-files
- PANORAMA project page: https://panorama-privacy-dataset.github.io/
- PANORAMA dataset card: https://huggingface.co/datasets/srirxml/PANORAMA
- PANORAMA-Plus dataset card: https://huggingface.co/datasets/srirxml/PANORAMA-Plus
- PANORAMA code: https://github.com/selvamsriram/PANORAMA-DataGen
- PANORAMA paper: https://arxiv.org/abs/2505.12238

## Review anonymization issue

The current paper necessarily cites PANORAMA because ProfileFoundry is derived from PANORAMA-Plus. For ACL/ARR review, direct links to author-owned Hugging Face and GitHub pages may deanonymize the submission. Recommended path:

1. Create an anonymized review repository or OpenReview supplementary archive.
2. Replace author-identifying URLs in `main.tex` with anonymous review links.
3. Cite PANORAMA in third person if required for scholarly completeness.
4. Add final author-owned URLs only in the camera-ready version.

## Dataset-card positioning

The standalone ProfileFoundry data card should make clear that:

- all records are synthetic;
- the dataset should not be used for impersonation, account creation, phishing, spam, or surveillance;
- demographic distributions are generator diagnostics, not population estimates;
- sensitive fields are fictional but should be handled as sensitive in downstream examples;
- the resource is intended for research, education, and benchmarking.
