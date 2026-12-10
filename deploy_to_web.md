# 🌐 Deploying & Running IQ_AI as a Public Website

This guide explains how to access IQ_AI in your browser right now, share it across your local network, or host it online with a free public web address.

---

## 1. Running Locally in Your Browser (ACTIVE NOW)

The web server has already been started. You can view the live website at:

- **Local URL (on your PC):** [http://localhost:8501](http://localhost:8501)
- **Network URL (on your Phone/Tablet/Other PC on same Wi-Fi):** `http://10.121.150.87:8501`

---

## 2. Instant Free Public Web Link (No Account Needed)

If you want to share a live public link to show anyone on the internet right now:

### Using LocalTunnel:
Open Command Prompt and run:
```bash
npx localtunnel --port 8501
```
It gives you an instant public URL like:
```
https://curvy-cctv-surveillance.loca.lt
```
*(Enter your public IP if prompted on first visit).*

### Using ngrok:
```bash
ngrok http 8501
```
Provides an encrypted `https://xxxx.ngrok-free.app` URL.

---

## 3. Host Online Permanently for Free (Streamlit Community Cloud)

Streamlit Cloud allows you to host IQ_AI with a permanent custom web address (e.g., `https://iq-ai-surveillance.streamlit.app`).

### Steps:
1. **Push your code to GitHub:**
   ```bash
   cd c:\Projects\PDF-chat-assistant\IQ_AI
   git init
   git add .
   git commit -m "Initial commit for IQ_AI Surveillance"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/IQ_AI.git
   git push -u origin main
   ```
2. **Go to [share.streamlit.io](https://share.streamlit.io)** and log in with GitHub.
3. Click **"New app"**.
4. Select your repository: `YOUR_USERNAME/IQ_AI`.
5. Set the Main file path: `app.py`.
6. Click **Deploy!**
7. Your website will be live 24/7 on the internet.

---

## 4. Host on Hugging Face Spaces (Alternative Free Host)

1. Go to [huggingface.co/spaces](https://huggingface.co/spaces) and click **"Create new Space"**.
2. Space SDK: Select **Streamlit**.
3. Upload or push all files from `IQ_AI/`.
4. Hugging Face automatically installs dependencies from `requirements.txt` and runs `app.py`.
5. You receive a link like: `https://huggingface.co/spaces/YOUR_NAME/iq-ai`.
