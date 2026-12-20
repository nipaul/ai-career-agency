<!--
EVAL PERSONA (fictional person, fictional employers, fictional numbers). Used only by evals/.
The section 0 decisions deliberately rule out values of every kind the guard handles (a percentage, a dollar figure,
a count, a month-year and a quoted title) with a different negation word each time, so the evals show the guard
works on the rule, not on the template's "$3M" example.
-->
<!-- INVENTORY START -->
## Priya Raman — Career Inventory (single source of truth)

Sources: resumes 2021–2026, performance reviews, personal GitHub.

---

### 0. Decisions

| # | Item | Decision |
|---|------|----------|
| D1 | Lumen Analytics title | Always **"Staff Data Engineer"**. The "Principal Engineer" label on the 2022 resume was a project label; never use it. |
| D2 | Lumen start date | **Sep 2019**. Don't use Jan 2019, which was the offer date. |
| D3 | Latency figure | **35%** p95 latency reduction across the platform. The 60% figure measured a single pipeline, not the platform. |
| D4 | Cloud savings | Use **$400K** annual cloud savings instead of $1.2M (a three-year total). |
| D5 | Team size | Lead of **6** engineers. Use 6 rather than 11: the org chart counted contractors who were not reports. |

---

### 1. Contact & identity

- Name: **Priya Raman** · Toronto, ON area
- Email priya.raman@example.com · Mobile 555-0142
- Education: Master of Science (Computer Science)

---

### 2. Roles (reverse chronological)

Tags: [DATA] pipelines/warehouse · [PLAT] platform · [LEAD] people leadership · [COST] cost · [ML] ML infrastructure

#### 2.1 Staff Data Engineer — Lumen Analytics
- Title: **"Staff Data Engineer"** (D1).
- Org line: `Lumen Analytics | Toronto, ON, Canada | Sep 2019 – Present`

Bullet bank:
- [PLAT][DATA] Rebuilt the streaming platform on Kafka and Spark, cutting p95 latency by **35%** for **14** product teams.
- [COST] Moved batch jobs to spot capacity on AWS and tuned Snowflake warehouses, saving **$400K** a year.
- [LEAD] Lead of a team of **6** engineers; ran hiring loops and quarterly planning.
- [ML] Built the feature store (Python, Airflow, dbt) used by **9** ML models in production.

#### 2.2 Data Engineer — Northwind Logistics
- Approved titles: "Data Engineer"; "Data Engineer, Routing"
- Org line: `Northwind Logistics | Waterloo, ON, Canada | Jun 2016 – Aug 2019`

Bullet bank:
- [DATA] Built the routing data warehouse on PostgreSQL, serving **2,000+** daily dashboard users.
- [DATA] Cut nightly ETL runtime from **7 hours** to **90 minutes** by rewriting jobs in Spark.

---

### 3. Skills

- **Languages:** Python, SQL, Scala.
- **Data:** Kafka, Spark, Airflow, dbt, Snowflake, PostgreSQL.
- **Cloud:** AWS, Terraform, Docker.

---

### 7. Third-party proof

- Former director, Lumen (name): "the reason our data platform stopped paging people at night".
<!-- INVENTORY END -->
