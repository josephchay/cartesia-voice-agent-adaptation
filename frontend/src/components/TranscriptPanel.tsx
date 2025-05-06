import React from "react";

export type Message = {
  role: "user" | "assistant";
  content: string;
  timestamp?: Date;
};

interface TranscriptPanelProps {
  messages: Message[];
}

export function TranscriptPanel({ messages }: TranscriptPanelProps) {
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when new messages arrive
  React.useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages]);

  return (
    <div className="flex flex-col h-full w-full items-start">
      <div className="w-full text-foreground py-4 relative">
        <div className="sticky bg-background py-2 top-0 flex flex-row justify-between items-center px-4 text-xs uppercase tracking-wider">
          <h3 className="font-mono font-semibold text-sm">Conversation</h3>
        </div>
        <div className="px-4 py-2 overflow-y-auto">
          <div className="flex flex-col gap-4">
            {messages.length === 0 ? (
              <div className="text-white/50 text-center py-4 italic">
                Your conversation will appear here
              </div>
            ) : (
              messages.map((message, index) => (
                <div key={index} className="flex flex-col mb-4">
                  <div
                    className={`font-mono uppercase text-xs font-bold ${
                      message.role === "user"
                        ? "text-cyan-400"
                        : "text-green-400"
                    }`}
                  >
                    {message.role === "user" ? "You" : "Linguify"}
                  </div>
                  <div className="text-white text-sm mt-1">
                    {message.content}
                  </div>
                </div>
              ))
            )}
            <div ref={messagesEndRef} />
          </div>
        </div>
      </div>
    </div>
  );
}
