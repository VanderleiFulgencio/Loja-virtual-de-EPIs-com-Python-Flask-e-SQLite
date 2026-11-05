# SafeWork EPIs - Loja virtual de Equipamentos de Proteção

Projeto de e-commerce desenvolvido para praticar back-end e banco de dados.

## Funcionalidades
- Catálogo de produtos com filtro por categoria
- Carrinho de compras
- Finalização de pedido com nome e e-mail
- Banco de dados SQLite

## Tecnologias
Python, Flask, SQLite, HTML e CSS

## Como rodar

1. Crie e ative o ambiente virtual:
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
2. Instale as dependências:
   ```
   pip install -r requirements.txt
   ```
3. Crie um arquivo `.env` na raiz (use o `.env.example` como modelo):
   ```
   SECRET_KEY=troque-por-uma-chave-longa-e-aleatoria
   FLASK_DEBUG=0
   ```
4. Execute:
   ```
   python app.py
   ```
5. Abra http://127.0.0.1:5000