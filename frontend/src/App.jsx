/**
 * Root Lumina AI Application Component.
 *
 * Data Flow:
 * 1. Sidebar manages multiple local chat threads (persisted in localStorage).
 * 2. InputBar captures text, voice input (useSpeechRecognition), and optional images (fileUtils).
 * 3. sendMessage() appends the user message, calls chatService.sendChatMessage() -> POST /chat,
 *    renders the assistant's Markdown reply in ChatWindow, and triggers voice output (useSpeechSynthesis).
 */
import { useState, useRef, useEffect } from "react";
import AnimatedBackground from "./layout/AnimatedBackground";
import Header from "./layout/Header";
import Sidebar from "./layout/Sidebar";
import ChatWindow from "./components/Chat/ChatWindow";
import InputBar from "./components/Input/InputBar";
import Lightbox from "./components/UI/Lightbox";

import { sendChatMessage } from "./services/chatService";
import { convertToBase64 } from "./utils/fileUtils";
import { useSpeechRecognition } from "./hooks/useSpeechRecognition";
import { useAutoScroll } from "./hooks/useAutoScroll";
import { useSpeechSynthesis } from "./hooks/useSpeechSynthesis";

function App() {
  /* -------------------- GLOBAL STATES -------------------- */

  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [activeSteps, setActiveSteps] = useState([]);
  const [expandedImage, setExpandedImage] = useState(null);
  const [attachedFile, setAttachedFile] = useState(null);

  /* -------------------- MULTI CHAT STATE -------------------- */

  const [chats, setChats] = useState(() => {
  const saved = localStorage.getItem("Lumina_chats");
  return saved
    ? JSON.parse(saved)
    : [{ id: 1, title: "New Chat", messages: [] }];
});

const [activeChatId, setActiveChatId] = useState(() => {
  const savedActive = localStorage.getItem("Lumina_active_chat");
  return savedActive ? JSON.parse(savedActive) : 1;
});

useEffect(() => {
    if (chats.length > 0 && !chats.find(c => c.id === activeChatId)) {
      setActiveChatId(chats[0].id);
    } else if (chats.length === 0) {
      const newChat = { id: Date.now(), title: "New Chat", messages: [] };
      setChats([newChat]);
      setActiveChatId(newChat.id);
    }
  }, [chats, activeChatId]);

  useEffect(() => {
    try {
      const serializableChats = chats.map(chat => ({
        ...chat,
        messages: chat.messages.map(({ image, ...rest }) =>
          image && !image.startsWith("blob:") ? { ...rest, image } : rest
        ),
      }));
      localStorage.setItem("Lumina_chats", JSON.stringify(serializableChats));
      localStorage.setItem("Lumina_active_chat", JSON.stringify(activeChatId));
    } catch {
      // Ignore storage quota errors
    }
  }, [chats, activeChatId]);

  const activeChat = chats.find(chat => chat.id === activeChatId);

  /* -------------------- REFS -------------------- */

  const scrollRef = useRef(null);
  const fileInputRef = useRef(null);

  /* -------------------- CUSTOM HOOKS -------------------- */

  const recognitionRef = useSpeechRecognition(setInput, setIsListening);
  const speak = useSpeechSynthesis();
  useAutoScroll(scrollRef, [activeChat?.messages, loading, activeSteps]);

  /* -------------------- SEND MESSAGE -------------------- */

  const sendMessage = async () => {
    if ((!input.trim() && !attachedFile) || loading) return;

    const currentInput = input.trim() || "Analyze and remember this photo.";
    let base64Image = null;
    let imagePreview = null;

    if (attachedFile && attachedFile.type.startsWith("image/")) {
      imagePreview = URL.createObjectURL(attachedFile);
      base64Image = await convertToBase64(attachedFile);
    }

    /* ---- Add USER message to active chat ---- */
    setChats(prev =>
      prev.map(chat =>
        chat.id === activeChatId
          ? {
              ...chat,
              messages: [
                ...chat.messages,
                { role: "user", content: currentInput, image: imagePreview }
              ]
            }
          : chat
      )
    );

    setInput("");
    setAttachedFile(null);
    setLoading(true);
    setActiveSteps([{ id: 0, status: "Connecting to Lumina AI...", icon: "⏳" }]);

    try {
      /* ---- API CALL (UNCHANGED) ---- */
      const data = await sendChatMessage(currentInput, base64Image);

      if (data.steps) {
        setActiveSteps(data.steps);
      }

      const replyText = data.reply || data.response || "⚠️ Empty response received from Lumina backend.";

      /* ---- Add Lumina AI reply to active chat ---- */
      setChats(prev =>
        prev.map(chat =>
          chat.id === activeChatId
            ? {
                ...chat,
                messages: [
                  ...chat.messages,
                  {
                    role: "Lumina",
                    content: replyText,
                    source: data.source
                  }
                ]
              }
            : chat
        )
      );

      setLoading(false);
      setActiveSteps([]);
      speak(replyText);

    } catch (error) {
      console.error("Lumina Offline", error);
      const detail = error?.response?.data?.detail || error?.message || "Could not reach Lumina backend.";
      setChats(prev =>
        prev.map(chat =>
          chat.id === activeChatId
            ? {
                ...chat,
                messages: [
                  ...chat.messages,
                  {
                    role: "Lumina",
                    content: `⚠️ Error getting reply: ${detail}`
                  }
                ]
              }
            : chat
        )
      );
      setLoading(false);
      setActiveSteps([]);
    }
  };

  /* -------------------- MIC HANDLER -------------------- */

  const handleMicClick = () => {
    setIsListening(true);
    recognitionRef.current?.start();
  };

  /* -------------------- FILE HANDLER -------------------- */

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) setAttachedFile(file);
  };

  /* -------------------- RENDER -------------------- */

  return (
    <div className="h-screen flex text-white">
      <AnimatedBackground />

      {/* -------- Sidebar -------- */}
      <Sidebar
        chats={chats}
        activeChatId={activeChatId}
        setActiveChatId={setActiveChatId}
        setChats={setChats}
      />

      {/* -------- Main Chat Area -------- */}
      <div className="flex flex-col flex-1 relative">
        <Lightbox
          expandedImage={expandedImage}
          setExpandedImage={setExpandedImage}
        />

        <Header />

        <ChatWindow
          history={activeChat?.messages || []}
          loading={loading}
          activeSteps={activeSteps}
          scrollRef={scrollRef}
          setExpandedImage={setExpandedImage}
        />

        <InputBar
          input={input}
          setInput={setInput}
          sendMessage={sendMessage}
          isListening={isListening}
          handleMicClick={handleMicClick}
          handleFileChange={handleFileChange}
          attachedFile={attachedFile}
          setAttachedFile={setAttachedFile}
          fileInputRef={fileInputRef}
          loading={loading}
        />
      </div>
    </div>
  );
}

export default App;