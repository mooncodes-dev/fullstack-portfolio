import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "UI/UX 디자이너 포트폴리오",
  description: "UI/UX 프로젝트와 프로토타입을 소개하고, 프로젝트 이름으로 검색할 수 있다. 방문자가 프로젝트에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
