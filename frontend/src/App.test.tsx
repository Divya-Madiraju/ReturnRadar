import { render, screen } from "@testing-library/react";
import App from "./App";

describe("ReturnRadar App Bootstrap", () => {
  it("renders workspace initialization title cleanly", () => {
    render(<App />);
    expect(screen.getByText(/ReturnRadar BI Platform/i)).toBeInTheDocument();
    expect(screen.getByText(/AI-Powered Return Intelligence/i)).toBeInTheDocument();
  });
});
