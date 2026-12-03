import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "UI/UX 디자인 포트폴리오",
  description: "앱 화면과 사용자 흐름 디자인을 정리하고, 앱 이름으로 작품을 검색할 수 있다. 방문자가 작품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
