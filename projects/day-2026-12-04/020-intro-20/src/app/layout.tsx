import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "이주 여성들의 자기소개 페이지",
  description: "여러 이주 여성의 정착 이야기와 한국 생활을 한곳에 모으고, 나라 이름으로 소개글을 검색할 수 있다. 관리자가 소개글을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
