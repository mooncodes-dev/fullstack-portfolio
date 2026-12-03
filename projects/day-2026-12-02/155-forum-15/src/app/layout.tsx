import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "천문 동호회 포럼",
  description: "천문 동호회 관측 후기와 장비를 나누고, 천체 이름으로 글을 검색할 수 있다. 회원가입과 로그인으로 나만의 글을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
