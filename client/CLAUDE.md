# client

웹 프론트엔드. React 19 + Vite 8 + TypeScript 7, lint 는 oxlint.
아키텍처: [../docs/architecture/client.md](../docs/architecture/client.md)

## 명령어 (이 디렉터리에서)

```bash
npm run lint
npm run build      # tsc -b && vite build — 타입 검사 포함
npm run dev
```

## 구조 규칙

- 서버 호출은 app-server 의 `/api/...` 만. llm-server 를 직접 호출하지 않는다.
- `fetch` 를 컴포넌트에 직접 쓰지 말고 `src/api/` 의 함수로 감싼다. 응답 타입은 `src/api/types.ts` 에 둔다.
- 기능 단위 폴더: `src/features/<feature>/{components,hooks,api}` . 여러 기능이 쓰는 것만 `src/shared/` 로.
- 컴포넌트는 함수형 + 훅. `any` 금지, props 타입 명시.
- 서버 상태(뉴스 목록 등)와 UI 상태(열림/닫힘)를 섞지 않는다.

## 하지 말 것

- `dist/` 수정 · 커밋 금지. `package-lock.json` 은 `npm install` 로만 바꾼다.
- 의존성 추가는 이유를 먼저 설명하고 사용자 확인 후.
