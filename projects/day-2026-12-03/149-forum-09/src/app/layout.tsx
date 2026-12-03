import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "등산 포럼 사이트",
  description: "등산 코스와 산행 후기를 나누는 포럼으로, 산 이름으로 게시글을 검색할 수 있다. 회원가입과 로그인으로 나만의 산행 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
