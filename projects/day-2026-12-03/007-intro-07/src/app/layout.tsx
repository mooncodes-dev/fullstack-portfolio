import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "웹 디자이너의 자기소개 페이지",
  description: "웹 디자인 작업과 포트폴리오를 소개하고, 프로젝트 이름으로 검색할 수 있다. 방문자가 프로젝트에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
