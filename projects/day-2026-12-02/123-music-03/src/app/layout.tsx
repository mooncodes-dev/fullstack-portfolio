import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "힙합 감상 공유",
  description: "힙합 앨범과 가사 감상을 공유하고, 아티스트 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 감상 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
