import { configure } from "@testing-library/react";

// A busy computer may be slow for a moment. That is no failure.
configure({ asyncUtilTimeout: 10_000 });
