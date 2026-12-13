import ChatWorkspace from "@/components/chat/ChatWorkspace";
import PageHeader from "@/components/dashboard/PageHeader";

export default function ChatPage() {
  return (
    <div className="lg:flex lg:h-full lg:min-h-0 lg:flex-col lg:overflow-hidden">
      <PageHeader
        title="Chat"
        eyebrow="Malay + English · Tamil + English"
        description="Pick your language, then speak or upload audio. The transcription appears below as soon as it is ready."
        compact
      />
      <ChatWorkspace compact />
    </div>
  );
}
