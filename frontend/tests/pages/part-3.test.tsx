import { vi } from "vitest";
import { checkPages } from "../every-page";

vi.mock("next/navigation", () => import("../navigation"));
checkPages(2, 4);
