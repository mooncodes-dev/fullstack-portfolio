import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "게임 기획자 포트폴리오 사이트",
  description: "게임 기획자의 기획서와 프로토타입을 포트폴리오로 보여주고, 방문자가 기획에 좋아요를 누를 수 있다. 게임 이름으로 프로젝트를 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
