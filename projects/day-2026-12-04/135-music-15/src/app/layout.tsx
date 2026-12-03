import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "칸트리 음악 추천 플랫폼",
  description: "칸트리 음악과 싱어송라이터를 추천하고, 가수 이름으로 곡을 검색할 수 있다. 회원가입과 로그인으로 나만의 플레이리스트를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
