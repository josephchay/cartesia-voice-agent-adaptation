import React, { useEffect } from "react";
import { useMaybeRoomContext } from "@livekit/components-react";
import {
  TranscriptionSegment,
  Participant,
  TrackPublication,
  RoomEvent,
} from "livekit-client";

export type Message = {
  role: "user" | "assistant";
  content: string;
  timestamp?: Date;
};

interface TranscriptPanelProps {
  messages: Message[];
  setMessages: React.Dispatch<React.SetStateAction<Message[]>>;
}

export function TranscriptPanel({
  messages,
  setMessages,
}: TranscriptPanelProps) {
  const room = useMaybeRoomContext();
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  // Handle LiveKit transcription events
  useEffect(() => {
    if (!room) {
      return;
    }

    const updateTranscriptions = (
      segments: TranscriptionSegment[],
      participant?: Participant,
      publication?: TrackPublication
    ) => {
      for (const segment of segments) {
        // Only process final transcripts to avoid duplicates
        if (segment.final) {
          // Determine if this is from the agent or user
          const isAgent = participant?.identity.startsWith("agent");

          setMessages((prev) => [
            ...prev,
            {
              role: isAgent ? "assistant" : "user",
              content: segment.text,
              timestamp: new Date(),
            },
          ]);
        }
      }
    };

    room.on(RoomEvent.TranscriptionReceived, updateTranscriptions);
    return () => {
      room.off(RoomEvent.TranscriptionReceived, updateTranscriptions);
    };
  }, [room, setMessages]);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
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
