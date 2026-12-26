"""Build the paper from paper.txt into the authors' IEEE conference template (US letter). Standard library only.

    python docs/paper/ieee_v6/build.py <template.docx>     -> paper_v6_1_named.docx and paper_v6_1_anonymous.docx (double-blind copy)
"""
import re
import struct
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).parent
FIG = HERE.parent / "figures"
ALT = {"p1_recall_by_size": "Line charts of recall by tenant size for two embedding models", "v5_source": "Scatter plots of calibration recall against own-query recall per tenant for two corpora and three models",
       "v5_policies": "Dot plots of the share of tenants meeting the target by policy, corpus and model", "v5_learned": "Dot plots of the share of tenants meeting the target and of the server time by policy on web hosts",
       "v6_load": "Dot plots of throughput and 95th percentile latency relative to ef 320 for six combinations of model and target",
       "v5_shift": "Dot plots of the share of tenants meeting the target when learned settings are moved to other tenants, corpora and models"}

REFS = {
 "pgvector": "A. Kane et al., “pgvector: Open-source vector similarity search for Postgres,” version 1.0.0, 2026, GitHub repository. [Online]. Available: https://github.com/pgvector/pgvector",
 "hnsw": "Y. A. Malkov and D. A. Yashunin, “Efficient and robust approximate nearest neighbor search using hierarchical navigable small world graphs,” *IEEE Trans. Pattern Anal. Mach. Intell.*, vol. 42, no. 4, 2020, doi: 10.1109/TPAMI.2018.2889473.",
 "pqr": "W.-K. Loh and S. Lee, “Per-query recall guarantees for approximate nearest neighbor search in dynamic vector databases,” 2026, arXiv:2611.07579.",
 "fdiskann": "S. Gollapudi et al., “Filtered-DiskANN: Graph algorithms for approximate nearest neighbor search with filters,” in *Proc. ACM Web Conf.*, 2023, doi: 10.1145/3543507.3583552.",
 "acorn": "L. Patel, P. Kraft, C. Guestrin, and M. Zaharia, “ACORN: Performant and predicate-agnostic search over vector embeddings and structured data,” *Proc. ACM Manag. Data*, 2024, doi: 10.1145/3654923.",
 "shi": "J. Shi, Y. Cai, and W. Zheng, “Filtered approximate nearest neighbor search: A unified benchmark and systematic experimental study,” 2025, arXiv:2509.07789.",
 "lu": "D. Lu et al., “An in-depth study of filter-agnostic vector search on a PostgreSQL database system,” *Proc. ACM Manag. Data*, 2026, doi: 10.1145/3802011.",
 "amanbayev": "A. Amanbayev, B. Tsan, T. Dang, and F. Rusu, “Filtered approximate nearest neighbor search in vector databases: System design and performance analysis,” 2026, arXiv:2602.11443.",
 "curator": "Y. Jin, Y. Wu, W. Hu, B. M. Maggs, X. Zhang, and D. Zhuo, “Curator: Efficient indexing for multi-tenant vector databases,” 2024, arXiv:2401.07119.",
 "honeybee": "H. Zhong, M. Lentz, N. Narodytska, A. Szekeres, and K. Rong, “HoneyBee: Efficient role-based access control for vector databases via dynamic partitioning,” *Proc. ACM Manag. Data*, 2026, doi: 10.1145/3786625.",
 "das": "N. Das, K. Devadkar, and A. Godbole, “Recall-bounded staleness for filtered multi-tenant ANN graph indexes under concurrent updates,” 2026, arXiv:2610.15130.",
 "singhal": "P. Singhal, “Tenant-safe nearest-neighbor retrieval in PostgreSQL/pgvector: A measured comparison of post-filtered HNSW, iterative scan, list-partitioning, and half-precision quantization,” Zenodo, 2026, doi: 10.5281/zenodo.24286318.",
 "tenantrecall": "atokim4, “pgvector-tenant-recall,” 2026, GitHub repository. [Online]. Available: https://github.com/atokim4/pgvector-tenant-recall",
 "filteredrecall": "O. Palika, “pgvector-filtered-recall,” 2026, GitHub repository. [Online]. Available: https://github.com/OmkarPalika/pgvector-filtered-recall",
 "doctor": "LeeGyeongPil, “pgvector-doctor,” 2026, GitHub repository. [Online]. Available: https://github.com/LeeGyeongPil/pgvector-doctor",
 "vader": "M. Chatzakis et al., “VADER: Filtered vector search with declarative recall,” *Proc. VLDB Endow.*, vol. 20, no. 3, pp. 927–940, 2026, doi: 10.14778/3860016.3860051.",
 "rcheck": "S. Mahdizadeh Shahri, M. Prammer, J. M. Patel, and A. Sriraman, “Analyzing and reducing search quality differences in vector similarity search,” 2026, arXiv:2608.25185.",
 "ctr": "M. Li, R. Mittal, S. Rana, S. Shetiya, G. Das, and N. Koudas, “Graph-based nearest-neighbor search with recall guarantees using graph spanners,” 2026, arXiv:2607.02338.",
 "ooddiskann": "S. Jaiswal, R. Krishnaswamy, A. Garg, H. V. Simhadri, and S. Agrawal, “OOD-DiskANN: Efficient and scalable graph ANNS for out-of-distribution queries,” 2022, arXiv:2211.12850.",
 "roargraph": "M. Chen, K. Zhang, Z. He, Y. Jing, and X. S. Wang, “RoarGraph: A projected bipartite graph for efficient cross-modal approximate nearest neighbor search,” *Proc. VLDB Endow.*, vol. 17, no. 11, pp. 2735–2749, 2024, doi: 10.14778/3681954.3681959.",
 "nomic": "Z. Nussbaum, J. X. Morris, B. Duderstadt, and A. Mulyar, “Nomic Embed: Training a reproducible long context text embedder,” accepted for *Trans. Mach. Learn. Res.*, 2024, arXiv:2402.01613.",
 "arctic": "L. Merrick, D. Xu, G. Nuti, and D. Campos, “Arctic-Embed: Scalable, efficient, and accurate text embedding models,” 2024, arXiv:2405.05374.",
 "marco": "Sentence Transformers, “msmarco-distilbert-cos-v5,” Hugging Face model card, revision c598d92. [Online]. Available: https://huggingface.co/sentence-transformers/msmarco-distilbert-cos-v5",
 "beir": "N. Thakur, N. Reimers, A. Rücklé, A. Srivastava, and I. Gurevych, “BEIR: A heterogenous benchmark for zero-shot evaluation of information retrieval models,” 2021, arXiv:2104.08663.",
 "sedata": "Flax Sentence Embeddings, “stackexchange_title_body_jsonl,” 2021, Hugging Face dataset, from the Stack Exchange data dump of June 2021. [Online]. Available: https://huggingface.co/datasets/flax-sentence-embeddings/stackexchange_title_body_jsonl",
 "recallwhat": "D. Dimitropoulos and N. Mamoulis, “ANN search: Recall what matters,” 2026, arXiv:2606.04522.",
 "conann": "S. Horchidan, F. Zeiher, H. Boström, and P. Carbone, “ConANN: Conformal approximate nearest neighbor search,” *Proc. VLDB Endow.*, vol. 19, no. 1, pp. 29–42, 2025, doi: 10.14778/3772181.3772184.",
 "crc": "A. N. Angelopoulos, S. Bates, A. Fisch, L. Lei, and T. Schuster, “Conformal risk control,” 2022, arXiv:2208.02814.",
 "darth": "M. Chatzakis, Y. Papakonstantinou, and T. Palpanas, “DARTH: Declarative recall through early termination for approximate nearest neighbor search,” *Proc. ACM Manag. Data*, vol. 3, no. 4, 2025, doi: 10.1145/3749160.",
 "adaef": "C. Zhang and R. J. Miller, “Distribution-aware exploration for adaptive HNSW search,” accepted for *SIGMOD*, 2026, arXiv:2512.06636.",
 "msmarco": "P. Bajaj et al., “MS MARCO: A human generated machine reading comprehension dataset,” 2016, arXiv:1611.09268.",
 "dtq": "R. Nogueira, W. Yang, J. Lin, and K. Cho, “Document expansion by query prediction,” 2019, arXiv:1904.08375.",
 "pgdocs": "PostgreSQL Global Development Group, “PostgreSQL 17 documentation: PREPARE,” 2026. [Online]. Available: https://www.postgresql.org/docs/17/sql-prepare.html",
}

TABLES = {
 "data": ("The three corpora of the calibration study", [63, 61, 61, 61],
          [['', 'Constructed', 'Stack Exchange', 'Web hosts'], ['Source', 'Seven BEIR collections', 'Public dump, June 2021', 'MS MARCO v2.1'], ['Documents', '795,048', '498,424', '543,958'], ['Tenants', '200 in each of 4 layouts', '89 sites', '130 hosts'], ['Indexed tenants', '440 (layout, tenant) pairs', '89', '130'], ['Documents per indexed tenant, min / median / max', '1,000 / 2,095 / 205,985', '1,001 / 2,740 / 43,546', '1,001 / 1,822 / 120,757'], ['Scored tenants', '95 pairs', '89', '130'], ['Evaluation queries per scored tenant', '50 to 300', '300', '55 to 300'], ['Document', 'Abstract, article, post or question', 'Body of a question', 'Passage of a web page'], ['Median words per document', '10 to 237 by collection', '96', '50'], ['Query', 'Benchmark query', 'Title of another question', 'Question to a search engine'], ['Real owner and topic', 'No', 'Yes', 'Real site, grouping by us'], ['Relevance labels', 'Yes', 'No', 'Not used']],
          "Tenants with fewer than 1,000 documents have no index and are scanned exactly."),
 "logfree": ('Tenants meeting the target (%) and mean time (ms), policies without a log', [42, 20.4, 20.4, 20.4, 20.4, 20.4, 20.4, 20.4, 20.4, 20.4, 20.4],
          [['', 'Def.', 'St.', '×4', 'One ef', 'Per ten.', '320', 'ms ×4', 'ms one', 'ms per', 'ms 320'], 'Constructed', ['arctic 0.95', '21.1', '32.3', '98.2', '87.4', '97.3', '97.9', '1.76', '0.65', '1.52', '1.95'], ['arctic 0.98', '0.0', '16.3', '93.4', '34.7', '95.4', '96.8', '5.45', '0.90', '5.70', '1.95'], ['nomic 0.95', '97.9', '98.6', '100', '97.9', '99.5', '100', '2.09', '0.61', '0.71', '2.96'], ['nomic 0.98', '91.6', '94.7', '99.6', '91.6', '98.6', '100', '5.87', '0.61', '2.18', '2.96'], ['marco 0.95', '91.6', '92.1', '98.9', '91.6', '97.7', '100', '2.06', '0.64', '0.90', '3.18'], ['marco 0.98', '76.8', '90.7', '98.7', '81.9', '97.6', '97.9', '11.77', '0.79', '1.96', '3.18'], 'Stack Exchange', ['arctic 0.95', '62.4', '62.4', '98.7', '96.1', '100', '99.4', '0.77', '0.63', '1.66', '1.22'], ['arctic 0.98', '12.4', '13.0', '93.7', '95.7', '100', '96.6', '0.94', '1.04', '3.58', '1.22'], ['nomic 0.95', '96.1', '96.1', '100', '100', '100', '100', '1.01', '0.63', '0.94', '1.63'], ['nomic 0.98', '64.6', '66.8', '100', '100', '100', '100', '1.06', '1.01', '2.07', '1.63'], ['marco 0.95', '73.6', '76.2', '100', '100', '100', '100', '1.14', '1.09', '2.93', '1.73'], ['marco 0.98', '27.5', '34.5', '99.5', '100', '100', '100', '2.63', '1.70', '8.54', '1.73'], 'Web hosts', ['arctic 0.95', '74.6', '74.6', '98.0', '91.5', '99.4', '100', '0.66', '0.43', '0.62', '1.03'], ['arctic 0.98', '38.5', '38.7', '95.7', '91.0', '99.6', '98.5', '0.73', '0.64', '1.34', '1.03'], ['nomic 0.95', '96.2', '96.2', '100', '99.2', '99.6', '100', '0.76', '0.48', '0.50', '1.20'], ['nomic 0.98', '81.5', '82.4', '99.5', '97.8', '99.7', '99.2', '0.86', '0.56', '1.00', '1.20'], ['marco 0.95', '94.6', '95.0', '100', '100', '100', '100', '0.98', '0.63', '0.77', '1.49'], ['marco 0.98', '76.2', '79.0', '99.9', '98.5', '99.8', '100', '1.83', '0.81', '1.22', '1.49']],
          'Def.: default. St.: stored vectors. ×4: stored vectors with a margin of four. One ef, per ten.: borrowed queries, one setting for all or one per tenant. 320: ef_search 320 for everyone. Time: median per tenant, then mean over tenants.'),
 "check": ('Checking a given setting with 50 queries: share approved (%)', [46, 28, 29, 29, 29, 29, 29, 29],
          [['', 'Too low', 'Low, St.', 'Low, Bor.', 'Low, Own', 'Good, St.', 'Good, Bor.', 'Good, Own'], 'Constructed tenants and sites (1,638 cases per step)', ['ef 40', '679', '75.3', '0.2', '2.4', '95.7', '17.6', '71.3'], ['ef 80', '257', '77.1', '1.2', '4.2', '97.9', '42.3', '85.9'], ['ef 160', '77', '85.9', '7.5', '8.6', '99.3', '70.5', '94.4'], ['ef 320', '14', '88.8', '30.8', '8.8', '99.7', '88.1', '97.6'], ['All 8 steps', '1198', '77.5', '2.7', '3.8', '99.0', '72.3', '93.2'], 'Web hosts (780 cases per step)', ['ef 40', '180', '89.6', '0.0', '3.6', '99.8', '11.7', '78.8'], ['ef 80', '54', '90.2', '0.7', '1.9', '99.9', '54.1', '92.6'], ['ef 160', '16', '95.4', '2.8', '3.1', '100.0', '87.1', '97.2'], ['ef 320', '3', '99.9', '15.5', '10.5', '100.0', '97.4', '99.0'], ['All 8 steps', '292', '91.0', '1.2', '3.4', '100.0', '79.8', '95.7']],
          "Too low: cases in which the tenant's own evaluation queries miss the target. Low: share of these that the check approves (lower is better). Good: share of the other cases that it approves (higher is better). St.: stored vectors. Bor.: borrowed queries. Own: own log, available for all sites and hosts and for 64 of the 95 constructed pairs."),
 "learned": ('Web hosts: new tenants meeting the target (%) and mean time (ms), 40 logged tenants', [41, 19.5, 19.5, 19.5, 19.5, 19.5, 19.5, 19.5, 19.5, 51],
          [['', 'One ef', 'Per ten.', 'Gen.', 'Bor.', 'ms one', 'ms per', 'ms gen.', 'ms bor.', 'One / per, time'], ['arctic 0.95', '96.3', '95.2', '98.1', '99.5', '0.62', '0.46', '0.48', '0.64', '1.37 [1.27, 1.48]'], ['arctic 0.98', '97.0', '97.1', '94.4', '99.6', '1.07', '1.02', '1.02', '1.36', '1.05 [0.77, 1.42]'], ['nomic 0.95', '97.1', '96.5', '99.5', '99.6', '0.38', '0.34', '0.37', '0.50', '1.14 [1.13, 1.15]'], ['nomic 0.98', '97.7', '97.1', '98.0', '99.7', '0.58', '0.57', '1.18', '0.99', '1.02 [0.82, 1.19]'], ['marco 0.95', '98.2', '96.5', '99.2', '100', '0.58', '0.45', '0.48', '0.77', '1.28 [1.26, 1.30]'], ['marco 0.98', '97.2', '96.7', '97.4', '99.8', '0.79', '0.74', '0.65', '1.20', '1.06 [0.91, 1.19]'], ['Mean', '97.2', '96.5', '97.8', '99.7', '0.67', '0.60', '0.70', '0.91', '1.12 [0.95, 1.29]']],
          'One ef, per ten.: learned from the logged tenants, one value or a regression. Gen.: generated questions. Bor.: borrowed queries. Last column: time of the single value over that of the regression, 95% interval. Values for Bor. differ slightly from Table III, which uses other random draws.'),
 "lat": ("Server latency p95 (ms) by tenant size", [78, 42, 42, 42, 42],
         [["Option", "<0.1%", "0.1–1%", "1–10%", "≥10%"], "nomic",
          ["Exact scan", "7.4", "33.8", "245", "423"], ["Shared, iterative (forced)", "77.3", "63.0", "11.7", "3.9"], ["Planner’s choice", "6.3", "51.1", "12.7", "3.7"], ["Partition per tenant", "4.6", "4.6", "2.3", "2.5"], "arctic",
          ["Exact scan", "3.3", "29.6", "403", "471"], ["Shared, iterative (forced)", "94.7", "70.2", "10.5", "1.9"], ["Planner’s choice", "2.5", "56.1", "12.4", "2.0"], ["Partition per tenant", "0.3", "0.6", "0.8", "0.9"]],
         "Pooled over queries of four layouts. Exact scans of the two models were run on different days."),
 "served": ("Tenants served within 50 ms (%), range over four layouts", [66, 45, 45, 45, 45],
         [["", "Recall ≥ 0.95, tenants", "Recall ≥ 0.98, tenants", "Recall ≥ 0.95, by queries", "Recall ≥ 0.98, by queries"], "nomic",
          ["Partitions", "99.0–100", "96.5–97.5", "78.9–100", "59.7–83.6"], ["Planner", "81.5–86.0", "81.5–86.0", "41.4–49.4", "41.4–49.4"], "arctic",
          ["Partitions", "80.5–86.5", "67.0–78.5", "42.6–45.4", "33.5–36.4"], ["Planner", "69.5–79.5", "69.5–79.5", "35.0–36.8", "35.0–36.8"], ["Exact, half prec.", "97.0–97.5", "97.0–97.5", "57.6–77.7", "57.6–77.7"]],
         "Served: mean recall@10 at or above the target and p95 of at most 50 ms. Half precision was timed on a table that also held full-precision vectors, which slows it or leaves it unchanged."),
 "hyp": ("Predictions recorded before the runs", [168, 78],
         [["Prediction", "Outcome"],
          ["Forced generic plans lower recall by ≥ 0.05 in some size group", "Held (−0.298)"], ["Generic plans disable partial indexes, p95 ≥ 5× higher", "Held (213×, 1–10%)"],
          ["Half precision is ≥ 2× faster at p95 for 1–10% tenants", "Failed (1.19×)"],
          ["Constructed: borrowed meets 0.95 for ≥ 95% of tenants", "Held (97.3%) ᵇ"], ["Constructed: stored meets it for ≥ 20 points fewer", "Held (65.8)"],
          ["Constructed: per-tenant takes ≤ 0.8× the time of one ef", "Failed (2.27×)"], ["Constructed: borrowed recall ≤ own recall in ≥ 80%", "Held (92.6%)"],
          ["Sites: borrowed meets 0.95 for ≥ 95% of sites", "Held (100%)"], ["Sites: stored meets it for ≥ 20 points fewer", "Held (37.5)"],
          ["Sites: borrowed recall ≤ own recall in ≥ 80%", "Held (98.9%)"], ["Sites: borrowed takes ≤ 1.5× the time of own log", "Failed (3.07×)"],
          ["marco, sites: stored overstates in ≥ 90%, borrowed ≤ own in ≥ 80%", "Held (100%, 100%)"], ["marco: borrowed meets 0.95 for ≥ 95% of tenants, both corpora", "Held (97.6%, 100%) ᵇ"],
          ["marco, sites: stored meets 0.98 for ≥ 20 points fewer", "Held (65.4)"], ["marco, sites: borrowed ≥ 2 points above stored ×4 at 0.98", "Failed (0.5)"], ["Calibrating all 89 sites takes < 5 minutes", "Held (72 s, 122 s)"],
          ["Hosts: regression serves ≥ 95% of new tenants on average, ≥ 92% in each case", "Held (96.5%, 95.2%)"], ["Hosts: regression faster than borrowed in ≥ 5 of 6, mean ratio ≥ 1.5", "Held (6, 1.55)"],
          ["Hosts: regression clearly faster than one learned value in ≥ 4 of 6", "Failed (3)"], ["Hosts: generated less strict than borrowed, ≥ 95% in fewer than 6 of 6", "Held (5)"],
          ["Hosts, larger tenants: regression serves < 95% on average", "Held (88.6%)"], ["Hosts, larger tenants: borrowed ≥ 95%, above regression in ≥ 4 of 6", "Held (99.5%, 6)"],
          ["Hosts, too-low defaults: borrowed approves < 2%, stored > 50%", "Held (0.0%, 89.6%)"], ["Hosts, good defaults: borrowed approves < 50%", "Held (11.7%)"],
          ["One learned value serves < 95% after a change of corpus (one direction) and of model", "Held (93.6%, 92.2%)"],
          ["Sites: generated serves ≥ 95% of sites on average", "Held (99.2%)"], ["Sites: generated serves fewer than borrowed, in less time", "Held (100%; 1.20, 3.31 ms) ᶜ"],
          ["16 clients: learned value ≥ 1.4× the throughput of 320, higher in ≥ 5 of 6", "Held (1.56×, 5)"], ["16 clients: learned value ≥ 1.1× the throughput of borrowed", "Held (1.16×)"],
          ["16 clients: p95 of the learned value ≤ 0.75× that of 320", "Held (0.54×)"]],
         "The first three refer to Section IV. Predictions for constructed tenants and sites refer to arctic unless marco is named, those for hosts to all six cases. ᵇ The 95% interval starts at 94%, so a value below 95% is not excluded. ᶜ Two predictions. Outcomes are those of the registered analyses (50 draws for the first two corpora) and can differ slightly from the text."),
}
AUTHORS = [("Avanish Pratap Singh", "avanish.23mim10017@vitbhopal.ac.in"), ("S. Devaraju", "pc.mim@vitbhopal.ac.in")]
W = "http://purl.oclc.org/ooxml/drawingml/"
R = "http://purl.oclc.org/ooxml/officeDocument/relationships"


class Doc:
    def __init__(self, src, anon):
        self.src, self.anon, self.body, self.cited, self.images = src, anon, [], [], []

    def runs(self, text, base=""):
        def cite(m):
            k = m[1]
            if k not in REFS:
                raise KeyError(k)
            if k not in self.cited:
                self.cited.append(k)
            return f"[{self.cited.index(k) + 1}]"
        text = re.sub(r"\[([a-z]+)\]", cite, text)
        text = re.sub(r"(?<=\d)-(?=\d)(?!13450)", "–", text) if "http" not in text and "arXiv" not in text and "doi" not in text else text
        text = text.replace('"', "\x01").replace("'", "’")
        text = re.sub(r"\x01([^\x01]*)\x01", r"“\1”", text)
        out = []
        for i, part in enumerate(re.split(r"\*(.+?)\*", text)):
            if part:
                pr = base + ("<w:i/><w:iCs/>" if i % 2 else "")
                out.append(f'<w:r>{f"<w:rPr>{pr}</w:rPr>" if pr else ""}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
        return "".join(out)

    def p(self, style, text, ppr="", base=""):
        self.body.append(f'<w:p><w:pPr><w:pStyle w:val="{style}"/>{ppr}</w:pPr>{self.runs(text, base)}</w:p>')

    def sect(self, cols, first=False, last=False):
        c = '<w:cols w:num="2" w:space="18pt"/>' if cols == 2 else '<w:cols w:space="36pt"/>'
        m = "45.35pt" if cols == 2 else "44.65pt"
        typ = "" if first else '<w:type w:val="continuous"/>'
        s = (f'<w:sectPr>{typ}<w:pgSz w:w="612pt" w:h="792pt" w:code="1"/><w:pgMar w:top="54pt" w:right="{m}" w:bottom="72pt" w:left="{m}" '
             f'w:header="36pt" w:footer="36pt" w:gutter="0pt"/>{c}<w:docGrid w:linePitch="360"/></w:sectPr>')
        self.body.append(s if last else f"<w:p><w:pPr>{s}</w:pPr></w:p>")

    def figure(self, name, cap):
        data = (FIG / f"{name}.png").read_bytes()
        w, h = struct.unpack(">II", data[16:24])
        self.images.append(name)
        n, cx = len(self.images), int(3.4 * 914400)
        cy = int(cx * h / w)
        self.body.append(
            f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="6pt" w:after="0pt"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline xmlns:wp="{W}wordprocessingDrawing" distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{100 + n}" name="Figure {n}" descr="{ALT[name]}"/>'
            f'<a:graphic xmlns:a="{W}main"><a:graphicData uri="{W}picture"><pic:pic xmlns:pic="{W}picture"><pic:nvPicPr><pic:cNvPr id="{100 + n}" name="{name}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="rIdFig{n}" xmlns:r="{R}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
        self.p("figurecaption", cap)

    def table(self, key):
        title, widths, rows, note = TABLES[key]
        self.p("tablehead", title, "<w:keepNext/>")
        small = key in ("logfree", "check", "learned", "data")
        sz = '<w:sz w:val="14"/><w:szCs w:val="14"/>' if small else ""
        line = lambda t: f'<w:{t} w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        x = ['<w:tbl><w:tblPr>' + f'<w:tblW w:w="{sum(widths)}pt" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>{line("top")}{line("bottom")}</w:tblBorders><w:tblLayout w:type="fixed"/>'
             '<w:tblCellMar><w:start w:w="2pt" w:type="dxa"/><w:end w:w="2pt" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}pt"/>' for w in widths) + "</w:tblGrid>"]
        for i, row in enumerate(rows):
            head = i == 0
            x.append(f'<w:tr><w:trPr><w:cantSplit/>{"<w:tblHeader/>" if head else ""}<w:jc w:val="center"/></w:trPr>')
            cells = [(row, sum(widths), len(widths))] if isinstance(row, str) else [(c, w, 1) for c, w in zip(row, widths)]
            for j, (c, w, span) in enumerate(cells):
                b = "<w:tcBorders>" + line("bottom") + "</w:tcBorders>" if head else ""
                jc = "start" if j == 0 or key in ("hyp", "data") else "end"
                base = ("<w:b/><w:bCs/>" if head else "<w:i/><w:iCs/>" if span > 1 else "") + sz
                keep = "<w:keepNext/>" if i < len(rows) - 1 or note else ""
                x.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}pt" w:type="dxa"/>{f"<w:gridSpan w:val={chr(34)}{span}{chr(34)}/>" if span > 1 else ""}{b}<w:vAlign w:val="{"bottom" if head else "center"}"/></w:tcPr>'
                         f'<w:p><w:pPr><w:pStyle w:val="tablecopy"/>{keep}<w:jc w:val="{jc}"/></w:pPr>{self.runs(c, base)}</w:p></w:tc>')
            x.append("</w:tr>")
        self.body.append("".join(x) + "</w:tbl>")
        self.body.append(f'<w:p><w:pPr><w:pStyle w:val="tablecopy"/><w:spacing w:before="2pt" w:after="10pt"/></w:pPr>{self.runs(note, "<w:sz w:val=" + chr(34) + "14" + chr(34) + "/>")}</w:p>')

    def build(self):
        tag = dict(re.findall(r"^@(\w+) (.*)$", self.src, re.M))
        self.p("papertitle", tag["title"], '<w:spacing w:before="5pt" w:after="5pt"/>')
        if self.anon:
            self.p("Author", "Anonymous authors, copy for double-blind review")
        else:
            br = "<w:r><w:br/></w:r>"
            cells = ""
            for n, mail in AUTHORS:
                t = lambda s, i=False: f'<w:r><w:rPr>{"<w:i/>" if i else ""}<w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr><w:t>{escape(s)}</w:t></w:r>'
                note = " (corresponding author)" if n.startswith("Avanish") else ""
                cells += (f'<w:tc><w:tcPr><w:tcW w:w="255pt" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="Author"/><w:spacing w:before="5pt" w:after="5pt"/></w:pPr>{t(n + note)}{br}'
                          f'{t("School of Computing Science Engineering and Artificial Intelligence (SCAI)", True)}{br}{t("VIT Bhopal University", True)}{br}{t("Bhopal, Madhya Pradesh, India")}{br}{t(mail)}</w:p></w:tc>')
            self.body.append('<w:tbl><w:tblPr><w:tblW w:w="510pt" w:type="dxa"/><w:jc w:val="center"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="255pt"/><w:gridCol w:w="255pt"/></w:tblGrid><w:tr>' + cells + "</w:tr></w:tbl>")
        self.sect(1, first=True)
        self.body.append(f'<w:p><w:pPr><w:pStyle w:val="Abstract"/></w:pPr><w:r><w:rPr><w:i/><w:iCs/></w:rPr><w:t>Abstract</w:t></w:r>{self.runs("—" + tag["abstract"])}</w:p>')
        self.p("Keywords", "Keywords—" + tag["keywords"])
        for line in self.src.split("\n"):
            if not line.strip() or line.startswith("@"):
                continue
            if line.startswith("## "):
                self.p("Heading2", line[3:])
            elif line.startswith("# "):
                self.p("Heading1", line[2:])
            elif line.startswith("- "):
                self.p("bulletlist", line[2:])
            elif line.startswith("!fig "):
                self.figure(*line[5:].split("|", 1))
            elif line.startswith("!table "):
                self.table(line[7:].strip())
            else:
                self.p("BodyText", line)
        self.p("Heading5", "Data Availability", "<w:keepNext/>")
        self.p("BodyText", tag["avail"])
        self.p("Heading5", "Acknowledgment", "<w:keepNext/>")
        self.p("BodyText", tag["ack"])
        self.p("Heading5", "References", "<w:keepNext/>")
        for k in list(self.cited):
            self.p("references", REFS[k], '<w:ind w:start="17.70pt" w:hanging="17.70pt"/>')
        self.sect(2, last=True)
        unused = set(REFS) - set(self.cited)
        assert not unused, unused
        return "".join(self.body)


def main():
    src = (HERE / "paper.txt").read_text(encoding="utf-8")
    z = zipfile.ZipFile(sys.argv[1])
    for anon in (False, True):
        d = Doc(src, anon)
        body = d.build()
        x = z.read("word/document.xml").decode("utf-8")
        i, j = x.index("<w:body>") + 8, x.rindex("</w:body>")
        out = HERE / f"paper_v6_1_{'anonymous' if anon else 'named'}.docx"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as o:
            for f in z.namelist():
                b = z.read(f)
                if f == "word/document.xml":
                    b = (x[:i] + body + x[j:]).encode("utf-8")
                elif f == "word/_rels/document.xml.rels":
                    r = "".join(f'<Relationship Id="rIdFig{n}" Type="{R}/image" Target="media/{m}.png"/>' for n, m in enumerate(d.images, 1))
                    b = b.decode().replace("</Relationships>", r + "</Relationships>").encode()
                elif f == "[Content_Types].xml" and b'Extension="png"' not in b:
                    b = b.decode().replace("<Default ", '<Default Extension="png" ContentType="image/png"/><Default ', 1).encode()
                elif f == "docProps/core.xml":
                    b = re.sub(rb"<dc:creator>.*?</dc:creator>", b"<dc:creator></dc:creator>", b)
                    title = escape(re.search(r"^@title (.*)$", src, re.M)[1]).encode()
                    b = re.sub(rb"<dc:title>.*?</dc:title>", lambda _: b"<dc:title>" + title + b"</dc:title>", b)
                    b = re.sub(rb"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", b"<cp:lastModifiedBy></cp:lastModifiedBy>", b)
                o.writestr(f, b)
            for m in d.images:
                o.write(FIG / f"{m}.png", f"word/media/{m}.png")
        print(out.name, len(d.cited), "references")


main()
