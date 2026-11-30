// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

// 受け取った ETH をそのまま別のアドレスへ送るだけの、コントラクトのウォレットの代わり。
contract Wallet {
    event Executed(address to, uint256 value, bool ok);

    receive() external payable {}

    function execute(address to, uint256 value) external payable {
        (bool ok, ) = to.call{value: value}("");
        emit Executed(to, value, ok);
    }

    function executeOrRevert(address to, uint256 value) external payable {
        (bool ok, ) = to.call{value: value}("");
        require(ok, "call failed");
    }
}

// ETH を受け取ると必ず失敗する宛先。
contract Rejecter {
    receive() external payable {
        revert("no ETH");
    }
}

// 呼ばれた側のコードを自分の文脈で動かす（DELEGATECALL）プロキシ。Safe などのウォレットと同じ形。
contract Proxy {
    address public immutable impl;

    constructor(address impl_) {
        impl = impl_;
    }

    receive() external payable {}

    fallback() external payable {
        (bool ok, bytes memory ret) = impl.delegatecall(msg.data);
        require(ok, string(ret));
    }
}

// value 付きで新しいコントラクトを作る工場。
contract Factory {
    function make() external payable returns (address c) {
        c = address(new Child{value: msg.value}());
    }
}

contract Child {
    constructor() payable {}
}

// 自分を消して残高を beneficiary へ送るコントラクト（EIP-6780 の後は、同じトランザクションで作った時だけ消える）。
contract Bomb {
    constructor() payable {}

    function boom(address beneficiary) external {
        selfdestruct(payable(beneficiary));
    }
}
