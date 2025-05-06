# Linguify Chatbot Voice Agent

This is a demo of Linguify

This includes a custom Next.js frontend and Python agent.

## Live Demo

## Running the example

### Frontend

Copy `.env.example` to `.env.local` and set the environment variables. Then run:

```bash
cd frontend
npm install
npm run dev
```

### Agent

Copy `.env.example` to `.env` and set the environment variables. Then run:

```bash
cd agent
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py dev
```
