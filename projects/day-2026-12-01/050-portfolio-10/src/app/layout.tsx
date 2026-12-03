import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캐릭터 디자인 포트폴리오",
  description: "디자인한 캐릭터와 설정화를 올리고, 캐릭터 이름으로 검색할 수 있다. 방문자가 캐릭터에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
