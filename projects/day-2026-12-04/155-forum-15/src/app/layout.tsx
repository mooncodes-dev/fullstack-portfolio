import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "롤플레잉 게임 포럼 사이트",
  description: "롤플레잉 게임 시나리오와 캐릭터를 나누는 포럼으로, 게임 이름으로 게시글을 검색할 수 있다. 회원가입과 로그인으로 나만의 게임 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
