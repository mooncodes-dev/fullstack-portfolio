import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "하프 연주곡 감상 페이지",
  description: "좋아하는 하프 연주곡과 음색을 기록하고, 회원가입과 로그인으로 나만의 감상 목록을 관리할 수 있다. 곡 제목으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
