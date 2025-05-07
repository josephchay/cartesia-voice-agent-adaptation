import React, { useEffect } from "react";
import { useMaybeRoomContext } from "@livekit/components-react";
import {
  TranscriptionSegment,
  Participant,
  TrackPublication,
  RoomEvent,
} from "livekit-client";
import { pdf } from "@react-pdf/renderer";
import { Document, Page, Text, StyleSheet, View } from "@react-pdf/renderer";

interface TranscriptDocumentProps {
  messages: Message[];
}

// Create styles for PDF document
const styles = StyleSheet.create({
  page: {
    flexDirection: "column",
    backgroundColor: "#FFFFFF",
    padding: 30,
  },
  title: {
    fontSize: 24,
    marginBottom: 10,
    textAlign: "center",
  },
  date: {
    fontSize: 12,
    marginBottom: 20,
    textAlign: "center",
    color: "#666",
  },
  messageHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 2,
  },
  timestamp: {
    fontSize: 8,
    color: "#666",
  },
  messageContainer: {
    marginBottom: 10,
  },
  userLabel: {
    fontSize: 10,
    fontWeight: "bold",
    color: "#0090ff",
  },
  aiLabel: {
    fontSize: 10,
    fontWeight: "bold",
    color: "#00cc88",
  },
  messageContent: {
    fontSize: 12,
    marginTop: 4,
  },
});

// TypeScript-enabled component with timezone
const TranscriptDocument: React.FC<TranscriptDocumentProps> = ({
  messages,
}) => (
  <Document>
    <Page size="A4" style={styles.page}>
      <Text style={styles.title}>Conversation Transcript - Linguify</Text>
      <Text style={styles.date}>
        Generated on:{" "}
        {new Date().toLocaleString(undefined, { timeZoneName: "short" })}
      </Text>

      {messages.map((message, index) => (
        <View key={index} style={styles.messageContainer}>
          <View style={styles.messageHeader}>
            <Text
              style={
                message.role === "user" ? styles.userLabel : styles.aiLabel
              }
            >
              {message.role === "user" ? "YOU" : "LINGUIFY"}
            </Text>
            {message.timestamp && (
              <Text style={styles.timestamp}>
                {message.timestamp.toLocaleTimeString()}
              </Text>
            )}
          </View>
          <Text style={styles.messageContent}>{message.content}</Text>
        </View>
      ))}
    </Page>
  </Document>
);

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

  //   // Add some sample data if empty to test scrolling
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

  // Function to handle PDF download
  const handleDownloadPDF = async () => {
    if (messages.length === 0) return;

    try {
      // Generate PDF document
      const blob = await pdf(
        <TranscriptDocument messages={messages} />
      ).toBlob();

      // Create a URL for the blob
      const url = URL.createObjectURL(blob);

      // Create a link element and trigger download
      const link = document.createElement("a");
      link.href = url;
      link.download = "linguify-conversation-transcript.pdf";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      // Clean up the URL object
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error("Error generating PDF:", error);
    }
  };

  return (
    <div className="flex flex-col h-full w-full items-start">
      <div className="w-full text-foreground py-4 relative">
        <div className="sticky bg-background py-2 top-0 flex flex-row justify-between items-center px-4 text-xs uppercase tracking-wider">
          <h3 className="font-mono font-semibold text-sm">Conversation</h3>
          {messages.length > 0 && (
            <button
              onClick={handleDownloadPDF}
              className="text-xs uppercase font-semibold text-cyan-400 hover:text-cyan-300 flex items-center gap-1"
              title="Download conversation as PDF"
            >
              <DownloadIcon /> PDF
            </button>
          )}
        </div>
        <div className="px-4 py-2 overflow-y-auto no-scrollbar">
          <div className="flex flex-col gap-4">
            {messages.map((message, index) => (
              <div key={index} className="flex flex-col mb-4">
                <div className="flex justify-between items-center">
                  <div
                    className={`font-mono uppercase text-xs font-bold ${
                      message.role === "user"
                        ? "text-cyan-400"
                        : "text-green-400"
                    }`}
                  >
                    {message.role === "user" ? "You" : "Linguify"}
                  </div>
                  {message.timestamp && (
                    <div className="text-white/60 text-xs">
                      {message.timestamp.toLocaleTimeString()}
                    </div>
                  )}
                </div>
                <div className="text-white text-sm mt-1">{message.content}</div>
              </div>
            ))}
            <div ref={messagesEndRef} />
          </div>
        </div>
      </div>
    </div>
  );
}

// Download icon component
const DownloadIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    width="16"
    height="16"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"></path>
    <polyline points="7 10 12 15 17 10"></polyline>
    <line x1="12" y1="15" x2="12" y2="3"></line>
  </svg>
);
