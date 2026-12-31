import { render, screen } from "@testing-library/react";
import { clearAuthSession } from "./api/client";
import App from "./App";

describe("ReturnRadar App Routing", () => {
  it("redirects unauthenticated visitors cleanly to Sign In page", () => {
    clearAuthSession();
    render(<App />);
    expect(screen.getByRole("heading", { name: "ReturnRadar" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sign in to ReturnRadar/i })).toBeInTheDocument();
  });
});
