import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "게임 음악 작곡가 포트폴리오",
  description: "작곡한 게임 음악과 사운드트랙을 소개하고, 회원가입과 로그인으로 나만의 곡을 관리할 수 있다. 곡 제목으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
