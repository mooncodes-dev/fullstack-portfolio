import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "별보기 날씨 사이트",
  description: "별보기 명소별 날씨와 구름 정보를 제공하고, 명소 이름으로 날씨 기록을 검색할 수 있다. 회원가입과 로그인으로 나만의 별보기 날씨 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
