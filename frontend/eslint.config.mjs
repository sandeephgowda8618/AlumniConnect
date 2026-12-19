import { defineConfig, globalIgnores } from 'eslint/config';
import nextVitals from 'eslint-config-next/core-web-vitals';

export default defineConfig([
  ...nextVitals,
  {
    rules: {
      // The app intentionally starts async data loads in mount effects. Keep
      // React's synchronous state-in-effect diagnostic visible without
      // blocking these established loading patterns.
      'react-hooks/set-state-in-effect': 'warn',
    },
  },
  globalIgnores(['.next/**', 'out/**', 'build/**', 'reports/**', 'next-env.d.ts']),
]);
