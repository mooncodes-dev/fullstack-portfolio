import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "발라드 명곡 추천 사이트",
  description: "발라드 명곡을 추천하고, 곡 이름으로 음악을 검색할 수 있다. 회원가입과 로그인으로 나만의 추천 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
