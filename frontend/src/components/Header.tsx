import { Button } from "@/components/button/Button";
import { ReactNode } from "react";

type PlaygroundHeader = {
  logo?: ReactNode;
  title?: ReactNode;
  height: number;
  onConnectClicked: () => void;
};

export const Header = ({ logo, title, height }: PlaygroundHeader) => {
  return (
    <div
      className={`flex gap-4 py-4 px-4 text-foreground justify-between items-center shrink-0 border-b border-white/20`}
      style={{
        height: height + "px",
      }}
    >
      <div className="flex flex-col md:flex-row md:items-center md:gap-3 md:basis-2/3">
        <div className="flex md:basis-1/2">
          Linguify
          {/* <a href="https://www.cartesia.ai" target="_blank">
            
          </a> */}
        </div>
        <div className="md:basis-1/2 md:text-center text-xs md:text-base font-semibold">
          {title}
        </div>
      </div>
      {/* <div className="flex md:basis-1/3 justify-end items-center gap-2">
        <a href="https://github.com/livekit/agents" target="_blank">
          <Button state="secondary" size="small">
            <div className="flex gap-2">
              <span>Learn more</span>
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="16"
                height="16"
                viewBox="0 0 16 16"
                fill="none"
              >
                <path
                  d="M9.33329 4L13.3333 7.99999L9.33329 12M12.6666 7.99999H2.66663"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="square"
                />
              </svg>
            </div>
          </Button>
        </a>
      </div> */}
    </div>
  );
};

const LLogo = () => (
  <svg
    width="28"
    height="28"
    viewBox="0 0 32 32"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <g>
      <path
        d="M6.401 25.599V19.2005V12.7995V6.401V0H0V6.401V12.7995V19.2005V25.599V32H6.401H12.7995H19.2005V25.599H12.7995H6.401Z"
        fill="#0066CC"
      />
      <path
        d="M19.2006 25.6012H12.7996V32.0002H19.2006V25.6012Z"
        fill="#003366"
      />
    </g>
  </svg>
);
