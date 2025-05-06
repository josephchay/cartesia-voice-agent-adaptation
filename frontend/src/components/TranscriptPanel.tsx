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
  id?: string; // Add an ID to track unique messages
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

  // Process LiveKit transcription events
  useEffect(() => {
    if (!room) return;

    const updateTranscriptions = (
      segments: TranscriptionSegment[],
      participant?: Participant,
      publication?: TrackPublication
    ) => {
      // Process only final segments
      const finalSegments = segments.filter((segment) => segment.final);

      if (finalSegments.length === 0) return;

      // Determine if this is from the agent or user
      const isAgent = participant?.identity.includes("agent");

      // Use newest segment text as it's most complete
      const latestSegment = finalSegments[finalSegments.length - 1];

      setMessages((prevMessages) => {
        // Check if this appears to be a duplicate of the last message
        const lastMessage =
          prevMessages.length > 0
            ? prevMessages[prevMessages.length - 1]
            : null;

        // If same role and very similar text, update the existing message
        if (
          lastMessage &&
          lastMessage.role === (isAgent ? "assistant" : "user") &&
          (lastMessage.content === latestSegment.text ||
            lastMessage.content.includes(latestSegment.text) ||
            latestSegment.text.includes(lastMessage.content))
        ) {
          // Update the existing message with the more complete text
          const updatedMessages = [...prevMessages];
          updatedMessages[updatedMessages.length - 1] = {
            ...lastMessage,
            content:
              latestSegment.text.length > lastMessage.content.length
                ? latestSegment.text
                : lastMessage.content,
          };
          return updatedMessages;
        }

        // Otherwise, add as a new message
        return [
          ...prevMessages,
          {
            role: isAgent ? "assistant" : "user",
            content: latestSegment.text,
            timestamp: new Date(),
            id: latestSegment.id,
          },
        ];
      });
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

  // Add some sample data if empty to test scrolling
  //   useEffect(() => {
  //     if (messages.length === 0) {
  //       const sampleMessages = [
  //         {
  //           role: "assistant" as const,
  //           content: "Hello! How can I help you today?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "user" as const,
  //           content: "I have questions about income tax in Malaysia.",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "I'd be happy to help with Malaysian income tax questions. What would you like to know?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "user" as const,
  //           content: "When is the deadline for filing taxes?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "For the year of assessment 2025, individual taxpayers in Malaysia need to file their income tax returns by April 30th, 2025. However, if you're filing as a business or self-employed, your deadline would be June 30th, 2025.",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "I'd be happy to help with Malaysian income tax questions. What would you like to know?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "user" as const,
  //           content: "When is the deadline for filing taxes?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "For the year of assessment 2025, individual taxpayers in Malaysia need to file their income tax returns by April 30th, 2025. However, if you're filing as a business or self-employed, your deadline would be June 30th, 2025.",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "I'd be happy to help with Malaysian income tax questions. What would you like to know?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "user" as const,
  //           content: "When is the deadline for filing taxes?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "For the year of assessment 2025, individual taxpayers in Malaysia need to file their income tax returns by April 30th, 2025. However, if you're filing as a business or self-employed, your deadline would be June 30th, 2025.",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "I'd be happy to help with Malaysian income tax questions. What would you like to know?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "user" as const,
  //           content: "When is the deadline for filing taxes?",
  //           timestamp: new Date(),
  //         },
  //         {
  //           role: "assistant" as const,
  //           content:
  //             "For the year of assessment 2025, individual taxpayers in Malaysia need to file their income tax returns by April 30th, 2025. However, if you're filing as a business or self-employed, your deadline would be June 30th, 2025.",
  //           timestamp: new Date(),
  //         },
  //       ];

  //       setMessages(sampleMessages);
  //     }
  //   }, [messages.length, setMessages]);

  return (
    <div className="flex flex-col h-full w-full items-start no-scrollbar">
      <div className="w-full text-foreground py-4 relative no-scrollbar">
        <div className="sticky bg-background py-2 top-0 flex flex-row justify-between items-center px-4 text-xs uppercase tracking-wider">
          <h3 className="font-mono font-semibold text-sm">Conversation</h3>
        </div>
        <div className="px-4 py-2 overflow-y-auto no-scrollbar h-full">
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
