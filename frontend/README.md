# Lumina AI — Frontend

React 19 + Vite + Tailwind CSS chat interface for Lumina AI.

## How the Frontend Connects

```text
User Input (Text / Mic / Image)
  └─▶ InputBar.jsx ──▶ App.jsx (sendMessage)
                         ├─▶ utils/fileUtils.js (convertToBase64)
                         ├─▶ services/chatService.js ──▶ POST http://localhost:8080/chat
                         ├─▶ ChatWindow.jsx (MessageBubble + ThinkingSteps)
                         ├─▶ hooks/useSpeechSynthesis.js (voice reply)
                         └─▶ localStorage ("Lumina_chats", "Lumina_active_chat")
```

## Directory Map (`src/`)

- **`App.jsx`**: Central chat state (`chats`, `activeChatId`, `loading`, `activeSteps`, `attachedFile`, `expandedImage`), `localStorage` sync, and backend API orchestration.
- **`services/chatService.js`**: Sends `POST /chat` requests via Axios (`VITE_API_URL` or `http://localhost:8080`).
- **`layout/`**:
  - `Header.jsx`: Top navigation banner.
  - `Sidebar.jsx`: Multi-chat drawer (`+ New Chat`, rename, switch, delete).
  - `AnimatedBackground.jsx`: Ambient background gradients with Framer Motion.
- **`components/Chat/`**:
  - `ChatWindow.jsx`: Scrollable message feed + `ThinkingSteps` indicator.
  - `MessageBubble.jsx`: Renders user/Lumina messages with Markdown (`react-markdown`) and syntax-highlighted code blocks (`react-syntax-highlighter`).
  - `ThinkingSteps.jsx`: Displays backend progress steps (`Querying long-term memory...`, `Searching the live web...`, etc.).
  - `WelcomeScreen.jsx`: Empty-chat landing view.
- **`components/Input/`**:
  - `InputBar.jsx`: Attachment button, `MicButton`, text input, and `Send` button.
  - `MicButton.jsx`: Voice dictation toggle.
  - `FilePreview.jsx`: Shows attached-image pill with remove action.
- **`components/UI/`**:
  - `Lightbox.jsx`: Fullscreen zoom modal for shared images.
  - `LoaderDots.jsx`: Animated waiting dots.
- **`hooks/`**:
  - `useAutoScroll.js`: Auto-scrolls chat container on new messages.
  - `useSpeechRecognition.js`: Browser Web Speech API dictation hook.
  - `useSpeechSynthesis.js`: Browser text-to-speech output hook.

## Running the Frontend

```powershell
cd frontend
npm install
npm run dev
```

Runs at `http://localhost:5173`.
