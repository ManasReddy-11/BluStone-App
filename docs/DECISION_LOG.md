# DECISION LOG

Empty Windows workspace, no usable global Python, Node, Git, Docker, psql or Ollama. Ryzen 5700G, 27.9 GiB visible RAM, 15.8 free, RTX 3060 Ti 8192 MiB via nvidia-smi, integrated Radeon, about 364 GB free disk. Choose Django 5.2 LTS server-rendered monolith before implementation for built-in CSRF, identity, templating, forms and migrations with one runtime. Trade React interactions and standalone API for simpler operation. SQLite single-machine demo, PostgreSQL for concurrent use. Separate database, process, hostname and secret per organization.
