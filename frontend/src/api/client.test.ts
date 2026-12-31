import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  apiClient,
  buildQueryString,
  clearAuthSession,
  saveAuthSession,
} from "./client";

describe("Typed API Client", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("serializes analytics filters while omitting empty values", () => {
    const qs = buildQueryString({
      date_from: "2026-01-01",
      date_to: "",
      category_id: "cat-1",
      supplier_id: undefined,
      sales_channel: "web_store",
    });
    expect(qs).toBe("?date_from=2026-01-01&category_id=cat-1&sales_channel=web_store");
    expect(buildQueryString({})).toBe("");
  });

  it("injects JWT token and rotates expired access token on 401", async () => {
    saveAuthSession({
      access_token: "old-access",
      refresh_token: "valid-refresh-token",
      token_type: "bearer",
      expires_in_minutes: 45,
      user: {
        id: "u-1",
        email: "admin@returnradar.io",
        full_name: "Admin",
        role: "admin",
        is_active: true,
        permissions: ["analytics:read"],
      },
    });

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Expired" }), { status: 401 })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "new-access",
            refresh_token: "new-refresh",
            token_type: "bearer",
            expires_in_minutes: 45,
            user: {
              id: "u-1",
              email: "admin@returnradar.io",
              full_name: "Admin",
              role: "admin",
              is_active: true,
              permissions: ["analytics:read"],
            },
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ total: 0, items: [] }), { status: 200 })
      );

    vi.stubGlobal("fetch", fetchMock);
    const data = await apiClient.anomalies.list();
    expect(data.total).toBe(0);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("throws ApiError with structured backend detail on HTTP failures", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify({ detail: "Permission denied" }), { status: 403 })
        )
    );

    await expect(apiClient.admin.roles()).rejects.toMatchObject({
      name: "ApiError",
      status: 403,
      message: "Permission denied",
    } satisfies Partial<ApiError>);
  });
});
