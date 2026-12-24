import { vi } from "vitest";
import { checkPages } from "../every-page";

vi.mock("next/navigation", () => import("../navigation"));
checkPages(3, 4);
